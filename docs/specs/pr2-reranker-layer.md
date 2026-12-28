# PR #2 規格書：獨立精排模型層（Cross-Encoder Reranker Layer）

- **分支**：`feat/pr2-reranker-layer`
- **目標**：在不盲目塞大 `TOP_K`、不汙染既有檢索與生成 Prompt 規則的前提下，於底層粗排（`Vector + BM25 + RRF`）之後加入獨立正交的精排層（`docqa/rerank.py`），將高相關段落精準推至前段，提升複合問題與跨文件精確度。

---

## 一、背景與設計原則

1. **為什麼不直接調大 `TOP_K`**：直接把送進 LLM 的段數拉高會導致 4B/8B 模型產生 Lost-in-the-Middle、增加推論延遲，並塞進更多雜訊段落。
2. **兩階段檢索（Two-Stage Retrieval）**：
   - **Stage 1 粗排（Recall）**：由 `search.hybrid()`（與 `search.merge()`）擴大召回至 `RERANK_CANDIDATES`（預設 `16` 段），保留 `VECTOR_KEEP` 語意保護名額。
   - **Stage 2 精排（Precision）**：由獨立模組 `docqa/rerank.py` 針對 `(query, candidate_passage)` 逐段評估實質相關性分數 `rerank_score ∈ [0, 1]`，重新排序後截斷為最終 `TOP_K` 段，並保留原本的 `vector_rank`、`bm25_rank`、`rrf` 與新增的 `rerank_score`、`rerank_rank`。
3. **100% 優雅降級（Graceful Degradation）**：
   - 當 `RERANK_ENABLED=false`、處於 `PURE_RAG` 模式、或本機尚未下載獨立 Reranker 模型／請求超時時，零報錯自動退回 Stage 1 RRF 原排序，不影響任何既有測試與功能。

---

## 二、後端規格

### 1. 設定參數（`docqa/config.py`）
- `RERANK_ENABLED = os.getenv("RERANK_ENABLED", "true").lower() in ("1", "true", "yes")`
- `RERANK_MODEL = os.getenv("RERANK_MODEL", "dengcao/Qwen3-Reranker-0.6B:Q8_0")`
- `RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "16"))`
- `RERANK_TIMEOUT = int(os.getenv("RERANK_TIMEOUT", "30"))`

### 2. 獨立精排模組（`docqa/rerank.py`）
- 提供函式：
  ```python
  def is_available() -> bool: ...
  def score_pairs(query: str, texts: list[str]) -> list[float] | None: ...
  def rerank(
      query: str,
      candidates: list[dict],
      chunks: list[dict],
      top_k: int,
      *,
      enabled: bool | None = None,
  ) -> tuple[list[dict], dict]:
      ...
  ```
- **打分實作策略（100% 本機 Ollama 零重型依賴，免裝 PyTorch）**：
  - 檢查 Ollama 是否已安裝 `config.RERANK_MODEL`（快取 60 秒避免每次都查 `/api/tags`，測試時可透過 `reset_cache()` 清除）。
  - 若 `RERANK_MODEL` 存在，透過 Ollama `/api/generate`（或 `/api/chat` with `logprobs` / structured relevance score）對每個 `(query, passage)` 計算 `[0.0, 1.0]` 相關性分數（對 Qwen3-Reranker 使用標準 Instruct + `<Query>` / `<Document>` 格式搭配 `num_predict=1` 與 `logprobs=True` 算 `yes / (yes + no)` 機率；若無 logprobs 則回退至 0–10 結構化分數正規化）。
  - 依 `(-rerank_score, original_rrf_rank)` 穩定排序，取前 `top_k` 段，並在每筆 dict 寫入 `rerank_score`（四捨五入至小數 4 位）與 `rerank_rank`（從 1 起算）。
  - 回傳 `(selected, meta)`，其中 `meta` 包含 `{"enabled": bool, "applied": bool, "model": str, "candidates": int, "selected": int, "fallback_reason": str}`。

### 3. Pipeline 串接（`docqa/pipeline.py`）
- 當精排啟用（且非 `PURE_RAG`）：
  - 粗排取 `max(config.TOP_K, config.RERANK_CANDIDATES)` 筆候選（涵蓋單問句與 `sub_questions` 合併）。
  - 呼叫 `rerank.rerank(question, raw_candidates, index.chunks, config.TOP_K)`，記錄 `timing["rerank"]`（毫秒）與 `trace["rerank"]`（摘要字串，例如 `"精排（Qwen3-Reranker-0.6B）：16 段 → 8 段"` 或 `"精排略過（模型未下載，維持 RRF 排序）"`）。
  - **不動 `versions.py`、`conflict.py`、`answer.py`、`verify.py` 的核心邏輯**。

---

## 三、前端規格（`web/src/`）

- `web/src/types/api.ts`：`SourceRank` 新增可選欄位 `rerank_score?: number | null`、`rerank_rank?: number | null`；`TraceInfo` 新增可選 `rerank?: string`。
- `web/src/components/sources/source-citation-rail.tsx`：若來源有 `rank.rerank_rank`，顯示精排徽章（例如 `精排 #1 · 0.94`）。
- `web/src/components/ai/trace-inspector.tsx`：於查詢過程顯示精排耗時與精排階段說明（`trace.rerank`）。

---

## 四、驗收標準與單元測試（`tests/test_rerank.py`）

1. Mock `score_pairs` 能將粗排第 5 名高分段落精準重排至第 1 名，並正確填寫 `rerank_score` 與 `rerank_rank`，同時保留原 `vector_rank`、`bm25_rank`、`rrf`。
2. `enabled=False` 或 `is_available() == False` 或連線失敗時，零報錯優雅降級回傳前 `top_k` 筆原 RRF 順序並記錄 `fallback_reason`。
3. `pipeline.answer_question()` 在開啟／關閉精排時皆正常通過，不破壞任何既有 63 項單元測試。
4. `uv run pytest -q` 全數通過、`uv run ruff check docqa eval tests samples` 零警告、`npm --prefix web run build` 成功編譯。
