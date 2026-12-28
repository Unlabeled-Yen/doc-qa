# PR #1 規格書：推理模型升級與動態切換架構（Model Upgrade & Runtime Switching）

- **分支**：`feat/pr1-model-upgrade`
- **目標**：在不修改任何業務 Prompt 規則、不造成打地鼠副作用的前提下，讓系統支援本機較大推理模型（如 `qwen3:8b` / `qwen3.5:9b` / `14b`）的無痛升級、動態切換與完全隔離的前後模型評測。

---

## 一、背景與問題

目前系統預設綁定 `qwen3.5:4b`。在 20 題跨類別盲測中，檢索召回率已達 **100%（19/19）**，但 4B 小模型在「多級距數值對表（Q08）」與「排障步驟關鍵料號摘要（Q16）」仍受限於基礎推理容量。本 PR 提供正交的**模型能力層升級機制**，不疊加 Prompt 補丁，直接提升基礎閱讀與表格對齊上限。

---

## 二、後端規格

### 1. 設定與模型參數（`docqa/config.py`）
- 新增可環境變數覆寫之參數：
  - `LLM_NUM_CTX = int(os.getenv("LLM_NUM_CTX", "8192"))`
  - `LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "180"))`
  - `PURE_RAG = os.getenv("DOCQA_PURE_RAG", "").lower() in ("1", "true", "yes")`（設為 `true` 時強制關閉 Wiki、Reranker 與 Calculator，用於純基準回歸對照）

### 2. 模型清單查詢與記憶體卸載（`docqa/llm.py`）
- 新增 `list_ollama_models() -> list[dict]`：
  - 呼叫 `GET {OLLAMA_URL}/api/tags`，回傳本機已下載模型清單（每筆含 `name`、`size_gb`、`is_embed`、`active`），過濾出非 embedding 模型供生成切換；連線失敗時回傳目前 `config.LLM_MODEL` 的單筆備援清單，不拋未處理例外。
- 新增 `unload_model(model_name: str | None = None) -> bool`：
  - 呼叫 `POST {OLLAMA_URL}/api/generate` 帶 `{"model": target, "keep_alive": 0}`，主動釋放前一個模型佔用的 Apple Silicon 記憶體，避免 16GB 機器切換 4B ↔ 8B 時記憶體爆掉，也確保前後評測上下文完全清空。
- `_chat()` 使用 `config.LLM_NUM_CTX` 與 `config.LLM_TIMEOUT`（不再寫死 `8192` / `180`）。

### 3. CLI 與 API 支援（`docqa/__main__.py`、`docqa/api.py`）
- `docqa/__main__.py`：新增 `--model <name>` 啟動參數，可覆寫 `config.LLM_MODEL`。
- `docqa/api.py`：
  - `GET /api/models`：回傳 `{"current": config.LLM_MODEL, "provider": config.LLM_PROVIDER, "models": llm.list_ollama_models()}`。
  - `POST /api/model`：接收 `{"model": "<name>"}`，驗證該模型非空（若為 Ollama 模式檢查是否在可用清單內，否則回 `400`），卸載舊模型後切換 `config.LLM_MODEL` 並回傳最新 `GET /api/info` 結構。

### 4. 評測 CLI 隔離支援（`eval/run_eval.py`）
- 新增 `--model <name>`：覆寫該次評測使用之 `config.LLM_MODEL`。
- 新增 `--pure-rag`：關閉 Wiki、Reranker 與 Calculator（設定 `config.PURE_RAG = True`），精準重現最初純 RAG 基準，與最新版在完全隔離行程下進行公平對照。

---

## 三、前端規格（`web/src/`）

- `web/src/types/api.ts`：新增 `ModelOption` 與 `ModelsResponse` 型別。
- `web/src/hooks/useDocQa.ts`：載入 `/api/models` 並提供 `switchModel(modelName: string)` 動作，切換成功後同步更新 `info.model`。
- 頂部／知識庫狀態列（`web/src/components/kb/status-chips.tsx` 或 `App.tsx`）：提供輕量本機模型切換下拉選單（顯示目前模型與大小，離線無外部依賴），讓使用者可直接於 UI 在 `qwen3.5:4b` 與升級模型間切換。

---

## 四、驗收標準與單元測試（`tests/test_model_upgrade.py`）

1. `GET /api/models` 與 `POST /api/model` 在 mock Ollama 下能列出模型、切換 `config.LLM_MODEL`、拒絕不存在模型（400）並呼叫 `unload_model`。
2. `config.PURE_RAG = True` 時 `pipeline.answer_question()` 跳過上層 Wiki 路由，維持純 RAG 路徑。
3. `uv run pytest -q` 全數通過、`uv run ruff check docqa eval tests samples` 零警告、`npm --prefix web run build` 成功編譯。
