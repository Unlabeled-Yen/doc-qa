# PR #3 規格書：工具職責分離——獨立 Calculator Tool 試算通道

- **分支**：`feat/pr3-calculator-tool`
- **目標**：**嚴格維持 `docqa/verify.py` 的「原文零衍生數字」查證紅線完全不動**；改為建立獨立正交的計算機工具通道（`docqa/calculator.py`），將「合約／規章原文條款查證」與「確定性 Python 算術試算」在架構、API 回傳結構與前端 UI 上徹底分離。

---

## 一、設計原則（不可違背之核心不變量）

1. **`docqa/verify.py` 維持 100% 原始嚴格契約**：絕不在 `verify.py` 開任何衍生算術後門；`sentences` 裡的每個數字仍必須 100% 能在引用原文找得到。
2. **確定性 Python `ast` 安全求值（零 `eval()`）**：永遠不信任 LLM 心算結果；LLM 僅負責從題目與引用原文中抽取結構化運算元（數值、來源標記、算式模板），實際結果一律由 Python `ast` 白名單四則運算器（僅允許 `+`, `-`, `*`, `/`, 括號與數字常數）算出。
3. **運算元溯源檢查（Operand Grounding）**：算式中的每個常數都必須通過 `textnorm.facts()` 驗證——要麼來自**使用者題目**（如 `120 萬元`、`45 天`），要麼來自**指定引用原文段落**（如 `萬分之五` → `0.0005`、`0.05%`）。若有任一常數找不到出處（例如模型捏造費率），整個試算立即捨棄，寧可不顯示試算卡也不放行假數字。

---

## 二、後端規格

### 1. 設定參數（`docqa/config.py`）
- `CALCULATOR_ENABLED = os.getenv("CALCULATOR_ENABLED", "true").lower() in ("1", "true", "yes")`

### 2. 獨立計算機模組（`docqa/calculator.py`）
- 提供函式：
  - `needs_calculation(question: str) -> bool`：以精準規則判斷題目是否包含明確算術試算需求（必須同時具備「題目內含至少一個具體輸入數值（金額／天數／數量）」以及「計算意圖關鍵詞」，如 `多少違約金|可收多少|可以收多少|一共|合計|總計|試算|計算|折算|共需|共可`），避免對一般單純查規定題（如「台北住宿一晚最多報多少」）誤觸。
  - `safe_eval(expression: str) -> float`：使用 Python `ast.parse(..., mode="eval")` 嚴格白名單四則運算（僅允許 `BinOp` `+ - * /`、`UnaryOp` `+ -`、`Constant` int/float），拒絕函式呼叫、屬性存取、變數名稱或過大數值（防 DoS），除以零或語法非法時拋 `ValueError`。
  - `compute(question: str, passages: list[dict], cited_sources: list[int] | None = None) -> tuple[list[dict], dict]`：
    - 若 `not needs_calculation(question)` 或 `passages` 為空，直接回傳 `([], {"input": 0, "output": 0})`（零額外 LLM 延遲！）。
    - 優先取已引用之段落（或前 6 段），呼叫 `llm.chat_json(...)` 要求模型輸出結構化算式 JSON（`label`、`expression`、`unit`、`source_n`、`basis_quote`、`inputs: [{name, value, from: "question"|"source"}]`）。
    - 程式端驗證：
      1. `source_n` 必須存在於 `passages`；
      2. 每個標為 `"question"` 的輸入值必須可對應於 `question`（支援中文單位換算：`120 萬元` ↔ `1200000`、`萬分之五` ↔ `0.0005`）；
      3. 每個標為 `"source"` 的輸入值必須可對應於 `passages[source_n]`（特別支援中文分數／比例：`萬分之五` → `0.0005`、`千分之三` → `0.003`、`百分之五` / `5%` → `0.05`）；
      4. 用 `safe_eval(expression)` 算出確定性數值 `result`，格式化成 `formatted`（如 `27,000 元`）；
      5. 回傳計算卡物件：
         ```python
         {
             "label": "逾期付款違約金試算",
             "expression": "1200000 * 0.0005 * 45",
             "result": 27000.0,
             "formatted": "27,000 元",
             "unit": "元",
             "source_n": 3,
             "source_title": "標準銷售合約範本",
             "basis_quote": "每逾一日按未付金額萬分之五加計違約金",
             "inputs": [...],
             "verified": True,
         }
         ```

### 3. Pipeline 與 API 回傳（`docqa/pipeline.py`、`docqa/present.py`）
- `pipeline.answer_question()` 在非 `insufficient`、非 `conflict`、非 `PURE_RAG` 且 `config.CALCULATOR_ENABLED` 時呼叫 `calculator.compute(...)`，計入 `timing["calculator"]` 與 `tokens`，並將結果放入回傳 dict 的獨立欄位 `"calculations": [...]`（未觸發時為 `[]`）。
- 即使答案中的衍生算術句被 `verify.py` 攔截（如 Q19），只要其餘條文句有效（`LEG-001 第 5 條第 2 款`），`status` 維持 `"grounded"`，原文句保持 100% 零幻覺，而確定性試算結果由獨立的 `calculations` 陣列呈現。

### 4. 評測整合（`eval/run_eval.py`）
- `visible(result)` 納入 `result.get("calculations", [])` 的 `label`、`formatted`、`expression` 與 `basis_quote`，使評測能正確驗證「使用者在畫面上看到的確定性試算結果」，而不需要放寬 `verify.py`！

---

## 三、前端規格（`web/src/`）

- `web/src/types/api.ts`：新增 `CalculationInput`、`CalculationItem`，於 `AskResult` 新增可選欄位 `calculations?: CalculationItem[]`。
- 新增 `web/src/components/ai/calculator-card.tsx`：
  - 獨立顯示於回答卡的「原文條款依據」下方，使用清晰的標籤區隔：**「程式試算結果（Python 確定性計算，與原文條文分離）」**。
  - 顯示計算項目名稱、格式化結果（如 `27,000 元`）、完整算式（等寬字體）、各輸入參數來源標籤（`來自提問` / `來自原文 [n]`）以及可點擊跳轉原文的 `[n]` 引用徽章。
  - 100% 離線、無 `dangerouslySetInnerHTML`、無 emoji。
- 於 `web/src/components/answer/answer-view.tsx` 掛載 `CalculatorCard`。

---

## 四、驗收標準與單元測試（`tests/test_calculator.py`）

1. `safe_eval` 正確計算四則運算與括號，並拒絕非法輸入（如 `__import__('os')`、屬性存取、除以零）。
2. `needs_calculation` 對計算題（如 `120 萬元貨款晚了 45 天，可以收多少違約金`）回傳 `True`，對一般規章查詢（如 `去台北出差住宿每晚最多報多少`、`50 萬伺服器要誰簽`）回傳 `False`。
3. 運算元溯源驗證：支援 `120 萬元 → 1200000`、`萬分之五 → 0.0005`；若 LLM 捏造原文不存在的費率（如把萬分之五亂寫成 `0.01`），系統必須拒絕產出試算卡（回傳 `[]`）。
4. `docqa/verify.py` 維持零改動，所有 63 項既有單元測試全數通過。
5. `uv run pytest -q` 全數通過、`uv run ruff check docqa eval tests samples` 零警告、`npm --prefix web run build` 成功編譯。
