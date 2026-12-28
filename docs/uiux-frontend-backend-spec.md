# 智慧文件問答與知識檢索系統 — UI/UX 體驗流程與前後端機制規劃規格書

> 本文件依據 `ui-ux-pro-max`、`ai-product-posture`（Sentient Design）、`ai-ux-patterns`（Shape of AI）、`impeccable`（Operate + Read 模式）、`design-agent-brief`（只給約束、不給傾向）與 `21st`／`secteam` 規範撰寫，作為 **方案 B（React + Vite + Tailwind CSS + shadcn/ui，以 Prompt Kit 與 21st Agent Elements 為主體框架）** 的前後端實作單一真實來源（Single Source of Truth）。

---

## 一、架構選型與主體框架定位（方案 B：2 + 3 主體框架）

### 1. 技術棧與離線執行原則
- **前端工程目錄**：`web/`（React 18 + TypeScript + Vite + Tailwind CSS 3.4 + Radix UI / shadcn/ui 底座）。
- **主體 AI 介面框架**：
  1. **Prompt Kit**（`/@ibelick/library/prompt-kit`，MIT）：負責問答輸入區（`PromptInput`）、空狀態四情境破冰範例與回答後追問引導（`PromptSuggestion`）。
  2. **21st Agent Elements**（`/@21st/library/agent-elements`，MIT）：負責多功能提問工作列（`InputBar`：前文記憶膠囊、追問／獨立新題切換、快速匯入入口）、檢索與版本比對狀態卡（`SearchTool`）、可摺疊查核與 RRF 追蹤面板（`ThinkingTool`）。
  3. **工作台骨架與文件查證元件**：結合 `shadcn/ui`（`Sidebar`、`Sheet`、`Tabs`、`Dialog`、`Popover`）、`ReUI`（`Resizable` 三欄拖曳分割）、`Motiq`（`SourceCitationRail` 右欄原文軌道）、`Shadcn Blocks`（`Timeline` 版本時間軸）、`Extend`（文件原頁／PDF 頁碼與切片定位檢視概念）及篩選列（`FilterTokenBar`、`FilterToolbar`）。
- **離線打包與同埠託管**：
  - `npm run build` 將前端完整編譯為純靜態資產輸出至 `docqa/static/`（`index.html` 與 `assets/*`）。
  - **嚴禁載入任何外部 CDN 資源**（無 Google Fonts 外部請求、無 `cdn.21st.dev` 等外部圖片、無外部 API 呼叫），確保 `uv run python -m docqa yuecheng` 在**完全斷網（關閉 Wi-Fi）**環境下 100% 正常運作。

### 2. 產品姿態與視覺設計系統（`ui-ux-pro-max` & `ai-product-posture`）
- **產品姿態**：**證據優先的檢索查證工作台（Tool-first + Iterative Chat）**。失敗後果為「高」（涉及報銷上限、規章效力、料號交期），一切介面設計以「放大人的查證與主導權、不替使用者私自選邊、不確定必明講」為最高準則。
- **視覺與排版規範（Minimalism & Swiss Style，`density: 8`）**：
  - 延續既有品牌主色系（深松綠 `--primary: #1f5f5b`、高對比墨色 `#182625`、中性灰底 `#f4f6f5`）並提供語意化四態色標：
    - `grounded`（✓ 有依據）：綠底深綠字（`#dcefe3` / `#175232`）
    - `version`（↻ 版本差異）：藍底深藍字（`#dde8f7` / `#1c447c`）
    - `conflict`（⇄ 內容矛盾）：橘底深褐字（`#fbe4d5` / `#823909`）
    - `insufficient`（－ 資料不足）：灰底深灰字（`#e4e7e6` / `#3b4745`）
  - 支援淺色／深色主題切換（本機 `localStorage`，預設淺色以利投影展示高對比閱讀）。
  - 閱讀字級：回答結論 `16px–17px`（行高 `1.65`），規章原文 `14px–15px`（行高 `1.7`），金額、日期、文號與檢索分數統一啟用 `font-variant-numeric: tabular-nums`。
  - 無障礙與觸控底線：所有可點擊控制項（含句內引用膠囊、篩選藥丸、移除按鈕）高度 ≥ `28px`（主要操作 ≥ `36px`），保留清晰 `:focus-visible` 外框，尊重 `prefers-reduced-motion`。

---

## 二、五階段使用者體驗（UX）狀態機與互動流程

```mermaid
stateDiagram-v2
    [*] --> ReadyCheck: 進入 http://127.0.0.1:8000
    ReadyCheck --> EmptyWayfinder: 取得 /api/info & /api/health & /api/documents
    EmptyWayfinder --> IngestVerify: 拖入或選擇 PDF/MD/TXT
    IngestVerify --> EmptyWayfinder: 確認或單場修正版本/生效日
    EmptyWayfinder --> DocReader: 點擊左欄任一文件 (Analog Default)
    DocReader --> StreamingAsk: 輸入問題或點選四情境範例卡
    EmptyWayfinder --> StreamingAsk: 輸入問題或點選四情境範例卡
    StreamingAsk --> EpistemicResult: NDJSON 串流完成 (search -> version -> write -> check)
    EpistemicResult --> CitationSync: 懸浮或點擊聚合引用膠囊
    CitationSync --> DocReader: 切換檢視整份文件全文或 PDF 原頁
    EpistemicResult --> StreamingAsk: 保留脈絡追問 或 切換「獨立新題」再問
```

### 階段 0：環境健康度與知識庫識別（Health & Data Ownership）
- 頂部導覽列顯示：系統名稱、目前知識庫徽章（例：`岳澄感測（範例）・384 份`）、**本機離線就緒指示燈**（呼叫 `GET /api/health` 檢查 Ollama 連線與 `qwen3.5:4b`、`bge-m3` 就緒狀態）與深淺色切換。
- 若 Ollama 未啟動或模型缺失，頂部顯示醒目非阻斷橫幅與具體指令提示（`ollama serve` / `ollama pull bge-m3 qwen3.5:4b`），但**不鎖死左欄文件瀏覽與全文閱讀功能（Analog Default）**。

### 階段 1：知識庫治理、多維度篩選與匯入確認（Left Rail — Governance & Tuners）
- **多檔拖曳匯入區（#6 概念自研）**：支援多選拖曳 `.pdf / .txt / .md`（≤10MB），逐檔呼叫 `POST /api/documents` 顯示即時進度（`匯入中 i/N`）。
- **匯入抽取確認卡（Draft Mode + Verification）**：匯入完成後，立即在左欄頂部以高優先卡片列出新匯入文件的自動抽取結果（標題、版本號、生效日／公告日、自動推導的關聯標籤如 `修改《差旅費用辦法》`），提供「確認收合」「立即修正版本資訊」「一秒移除」三顆動作，無須在 385 份清單裡手動搜尋。
- **三層文件檢索與篩選器（#3 FilterTokenBar + #4 FilterToolbar + #5 狀態單選藥丸自研）**：
  1. 關鍵字即時搜尋（比對標題、檔名、文號 `doc_no`、關係標籤）。
  2. 狀態快速單選藥丸列（附即時筆數）：`全部`、`現行有效`、`改版／修改公告`、`撤回／草案／未生效`、`待補日期`。
  3. 進階篩選 Token（可依副檔名 `.pdf` / `.md` / `.txt` 或規範家族 `family_key` 聚合檢視，已選條件顯示於 `FilterToolbar` 可單顆移除或一鍵清除）。
- **Analog Default（非 AI 純閱讀退路）**：點擊左欄任一文件卡片主體，右欄立刻切換為**「文件全文／原檔檢視模式」**（呼叫 `GET /api/documents/{id}` 載入完整章節切片，若是 PDF 更可切換至 `GET /api/documents/{id}/file#page=1` 原頁檢視），即使模型服務離線也能查閱規章。

### 階段 2：破冰引導與可見脈絡提問（Center Pane — Wayfinders & InputBar）
- **空狀態破冰（#7 PromptSuggestion）**：
  - 若知識庫有文件（如 `yuecheng` 384 份）：顯示四大情境範例題卡（對應 `✓ 一般／跨文件查詢`、`↻ 版本差異與撤回排除`、`⇄ 文件內容矛盾並列`、`－ 資料不足誠實拒答`），點擊即填入並送出。
  - 若知識庫為空（如 `blank`）：顯示空知識庫引導卡與「選擇檔案匯入」主按鈕。
- **可見對話記憶與模式切換（#8 PromptInput + #9 InputBar）**：
  - 提問框上方明確顯示目前對話模式開關：**`接續追問（帶入前文）`** vs. **`獨立新題（不帶前文）`**，並提供「清空對話」按鈕。
  - 當 `history` 有前文時，以**可單顆點 `×` 移除的前文脈絡膠囊（Context Pills）**列出目前記住的 `1～3` 題改寫後問題。使用者若直接點「獨立新題」或在範例卡點新情境題，自動不帶舊 `history`，徹底消除展示時忘記按「開始新對話」導致追問污染的痛點。
  - 支援 IME 中文選字保護（`!e.nativeEvent.isComposing` 時 `Enter` 送出、`Shift+Enter` 換行）與工具列快速夾帶新文件匯入。

### 階段 3：透明檢索與規則查核進度流（Stream of Thought）
- 送出問題後，渲染 **21st Agent Elements** 的 `SearchTool`（#10）與四階段即時步進狀態：
  1. `search`（混合檢索：向量 `bge-m3` + BM25 RRF 合併 / 追問改寫）
  2. `version`（程式規則比對版本、撤回公告與文件矛盾）
  3. `write`（本機模型依有效段落作答；若確認矛盾則短路跳過）
  4. `check`（程式逐句核對引用編號、金額與日期）
- 附帶讀秒計時器與「核對通過後才顯示結論」的信任說明。

### 階段 4：四態回答呈現與漸進揭露（Four Epistemic States & Progressive Disclosure）
- 頂部顯示原始提問（若有追問改寫，併列顯示 `系統理解追問為：…` — **Shared Vision**）與醒目的四態徽章。
- **四態分流視圖**：
  1. **`✓ 有依據 (grounded)`**：大字級逐句結論＋句末**聚合引用膠囊**；無來源或數值未命中的句子標上琥珀色警告橫條（**Caveat**）。
  2. **`↻ 版本差異 (version)`**：
     - 置頂顯示**現行結論**（逐句附聚合引用膠囊）。
     - 下方採用 **Tabs 分頁漸進揭露**（解決舊介面一次攤開 5 組方框與長表格的視覺塞車）：
       - **分頁 A：`條文變更對照`（預設開啟）**：預設**僅展開新舊文字有實質差異**的條文對照卡（左側舊版刪除線紅底標記 vs 右側現行綠底高亮差異字詞，附判斷規則說明）；新舊文字完全相同的附帶條文自動收進「展開其餘 N 條未變動附帶條文」摺疊區。
       - **分頁 B：`版本演進時間軸`（#16 Timeline）**：以垂直節點時間軸呈現「原規定生效 → 中間撤回公告（紅標已撤回）→ 現行更正／修改公告（綠標現行）」。
       - **分頁 C：`查詢與核對過程`（#11 ThinkingTool）**：結構化呈現檢索範圍、RRF 排名表（向量名次／分數、BM25 名次）、送入模型段落、套用規則、核對結果、分段耗時視覺條與 Token 用量。
  3. **`⇄ 內容矛盾 (conflict)`**：明確告知「文件之間寫法不同，系統不替使用者私自選邊」，並排呈現衝突雙方的出處脈絡、原文句子與引用膠囊，下方提供「在左欄定位這兩份文件以修正日期／版本」快捷按鈕。
  4. **`－ 資料不足 (insufficient)`**：誠實拒答並列出 `缺少資訊說明`、最接近的 3 個參考段落（可點開看右欄原文）與已檢索的文件範圍摘要（可展開完整清單）。
- 回答底部附：**引用來源彙整列（#14 概念自研）**、附註提醒（`notes`）與 **脈絡追問建議按鈕（#7 PromptSuggestion）**。

### 階段 5：雙向引用膠囊與右側原文查證軌道（Bi-directional Grounding）
- **句內聚合引用膠囊（#13 概念自研）**：
  - 若同一句話引用同一份文件的多個切片（例如 `[8, 9, 10]` 皆屬 `travel-expense-2026.pdf`），自動合併渲染為單顆膠囊（例：`[8] 差旅費用辦法 +2`），不同文件則各自成顆（例：`[7] 住宿上限調整公告`）。
  - **懸浮／點擊預覽（Popover Carousel）**：滑鼠移上或鍵盤聚焦點開時，浮出小卡顯示文件標題、生效日、章節頁碼與黃底標亮原句；若含同檔多段，小卡頂部可左右切換 `1 / 3`；點擊「在右欄定位」即捲動並高亮右欄對應段落。
- **右側來源與文件查證欄（#12 SourceCitationRail + #15 Document / PDF Grounding Viewer）**：
  - 支援兩種檢視分頁切換：
    1. **`本次引用依據`**：依「核心引用段落（有黃底 `marks`）」與「其他找回的候選段落（可摺疊）」分組；每張來源卡顯示 `[n] 檔名`、頁碼、章節、角色標籤（`檢索第 n 名` / `因公告修改關係加入` / `舊版對照` / `矛盾對照` / `二輪料號檢索`）、修改提醒標籤與黃底高亮內文；點擊卡片可反向高亮中欄引用該來源的回答句（**雙向聯動**），並提供「檢視整份文件／PDF 原頁」按鈕。
    2. **`文件全文／PDF 原頁`（#15 + Analog Default）**：顯示所選文件的完整 Metadata、版本關係鏈，以及「結構化章節切片全文（自動捲動至目標條號／頁碼並標亮）」與（當檔案為 `.pdf` 且原檔存在時）「內嵌 PDF 原頁預覽（`/api/documents/{id}/file#page=N`）」雙模式切換！
- **響應式與三欄縮放（#1 Sidebar + #2 Resizable）**：
  - 桌機（`≥1024px`）：三欄 `ResizablePanelGroup`（左欄預設 `22%` 可一鍵收合、中欄 `46%`、右欄 `32%` 可一鍵收合）。
  - 平板／窄視窗（`<1024px`）：中欄問答全寬顯示，左欄「知識庫文件」與右欄「來源原文」自動轉為頂部／底部觸發的滑出抽屜（`Sheet`），點擊句內引用膠囊時自動滑開右側原文抽屜並捲動到位。

---

## 三、前後端機制與 API 契約規格（100% 向後相容）

> **鐵律**：既有端點（`GET /`、`GET /api/info`、`GET /api/documents`、`POST /api/documents`、`PATCH /api/documents/{doc_id}`、`DELETE /api/documents/{doc_id}`、`POST /api/ask`）的所有既有欄位名稱、型別與狀態碼**完全保留不變**，確保 `uv run pytest` 既有 50 項測試與 `eval/run_eval.py` 零修改全數通過；僅允許新增選用／擴充欄位與新增端點。

### 1. `GET /api/info`（擴充回傳欄位）
保留 `kb`、`name`、`model`，新增知識庫統計與破冰範例題：
```json
{
  "kb": "yuecheng",
  "name": "岳澄感測（範例）",
  "model": "qwen3.5:4b",
  "embed_model": "bge-m3",
  "provider": "ollama",
  "doc_count": 384,
  "active_chunk_count": 2860,
  "starters": [
    {
      "category": "version",
      "badge": "↻ 版本差異與撤回排除",
      "question": "去台北出差，住宿每晚可以報多少？",
      "hint": "自動排除已撤回公告，對照原辦法與最新生效修正"
    },
    {
      "category": "conflict",
      "badge": "⇄ 文件內容矛盾並列",
      "question": "TH 系列感測器的標準交期與上游晶片交付週期現在是多少？",
      "hint": "偵測同日文件數值衝突，直接並列原文不私自選邊"
    },
    {
      "category": "grounded",
      "badge": "✓ 跨文件料號整合",
      "question": "YC-PE-140 停產後要改用哪個料號？換的時候要另外準備什麼配件？",
      "hint": "二輪檢索串聯停產通報與替換配件規範"
    },
    {
      "category": "insufficient",
      "badge": "－ 資料不足誠實拒答",
      "question": "公司有提供員工宿舍嗎？",
      "hint": "知識庫無相關規定時誠實說明缺少依據，絕不臆測"
    }
  ]
}
```
（針對 `blank` 或其他自建庫於有文件時提供通用規章查詢提示。）

### 2. 新增 `GET /api/health`（本機模型服務即時健康檢查）
以短逾時（`2.5s`）探測 `OLLAMA_URL/api/tags`（若 `LLM_PROVIDER == "openai"` 則檢查設定完整性），絕不拋出 503 中斷前端初始化：
```json
{
  "ok": true,
  "provider": "ollama",
  "service_reachable": true,
  "llm_model": "qwen3.5:4b",
  "llm_ready": true,
  "embed_model": "bge-m3",
  "embed_ready": true,
  "message": "本機離線模型已就緒"
}
```

### 3. `GET /api/documents`（擴充治理分類與關聯欄位）
每筆文件物件保留既有欄位（`id`, `filename`, `sha256`, `title`, `version`, `effective_date`, `announce_date`, `doc_no`, `status`, `notes`, `chunk_count`, `tags`），新增：
- `category`: `"active" | "amended" | "superseded" | "void" | "draft" | "pending"`
  - 判定優先序：`doc_id in state["void"] or doc_id in state["revoked"]` → `"void"`；`doc_id in state["drafts"]` → `"draft"`；`doc_id in state["pending"]` → `"pending"`；`doc_id in state["superseded"]` → `"superseded"`；若為修改／更正公告來源或被有效公告修改之目標文件 → `"amended"`；其餘有效文件 → `"active"`。
- `has_date`: `bool`（`bool(effective_date or announce_date)`）
- `family_key`: `str`（使用 `versions.title_key(title)` 算出之規範家族鍵，供前端同家族版本聚合）
- `has_raw_file`: `bool`（是否有對應原始 PDF/MD/TXT 可供下載或 PDF 原頁預覽）
- `relations`: `list[{"kind": str, "doc_id": int, "title": str, "filename": str}]`（結構化列出取代、被取代、撤回、修改、被修改關係）

### 4. `POST /api/documents`（擴充匯入確認卡所需欄位＋保存上傳原檔）
- 上傳成功（`status == "added"`）時，將原始二進位檔安全寫入 `var/uploads/{config.KB}/{doc_id}{ext}`（限制副檔名白名單 `.pdf/.txt/.md` 與檔名淨化），並在回傳結果物件保留 `status`, `filename`, `doc_id`, `message` 之外，額外附上該文件的完整擴充物件欄位（`doc`: 與 `GET /api/documents` 單筆結構一致），讓前端不需二次比對即可直接彈出「匯入抽取確認卡」。
- `DELETE /api/documents/{doc_id}` 移除資料庫紀錄時，同步清理 `var/uploads/{config.KB}/{doc_id}.*`（若存在）。

### 5. 新增 `GET /api/documents/{doc_id}` 與 `GET /api/documents/{doc_id}/file`（全文閱讀與 PDF 原頁定位）
- `GET /api/documents/{doc_id}`：回傳單一文件的擴充 Metadata（同 `GET /api/documents` 單筆）加上 `chunks: list[{id, seq, heading, clause, page, page_end, text}]`。找不到回 `404`。
- `GET /api/documents/{doc_id}/file`：依序查找 `var/uploads/{config.KB}/{doc_id}{ext}` 與 `samples/{config.KB}/`（若為內建知識庫，依 `filename` 安全比對位於範例目錄內之檔案，嚴格驗證 `resolve().is_relative_to(...)` 防範路徑穿越），以正確 `media_type`（`application/pdf`、`text/markdown; charset=utf-8`、`text/plain; charset=utf-8`）與 `Content-Disposition: inline` 回傳；找不到原檔時回 `404`。

### 6. 靜態前端資源掛載（`docqa/api.py`）
- 當 `docqa/static/assets/` 存在時，使用 `StaticFiles` 掛載 `/assets`（以及根目錄靜態圖示／檔案），`GET /` 維持回傳 `docqa/static/index.html`，確保單一 `uvicorn` 進程同時提供 API 與 React 編譯後介面。

---

## 四、16 項 21st 元件與建議項目完整落地對照表

| # | 項目名稱 | 來源框架／路徑 | 授權狀態 | 專案落地方針與位置 |
| --- | --- | --- | --- | --- |
| 1 | **Sidebar + Responsive Sheet** | `@shadcn/components/sidebar` | MIT | 存入 `vendor-21st/shadcn__sidebar/`，移植至 `web/src/components/ui/sidebar-shell.tsx`（桌機可收合左欄、窄螢幕 Sheet 抽屜） |
| 2 | **Resizable Split Panes** | `@sean0205/components/resizable` (ReUI) | MIT | 存入 `vendor-21st/sean0205__resizable/`，移植至 `web/src/components/ui/resizable.tsx`（三欄自由拖曳寬度與雙擊復位） |
| 3 | **Filter Token Bar** | `@laziekiki/components/filter-token-bar` | MIT | 存入 `vendor-21st/laziekiki__filter-token-bar/`，移植至 `web/src/components/kb/filter-token-bar.tsx`（副檔名、家族、日期進階篩選） |
| 4 | **Filter Toolbar** | `@kuratlielia/components/filter-toolbar` | MIT | 存入 `vendor-21st/kuratlielia__filter-toolbar/`，移植至 `web/src/components/kb/filter-toolbar.tsx`（已套用條件藥丸與一鍵清除） |
| 5 | **Status Chip Filter** | 概念參考（21st 未標示授權） | 未標示授權 | **不抓原始碼**；於 `web/src/components/kb/status-chips.tsx` 自研語意化單選藥丸列（全部／現行／改版公告／撤回草案／待補日期＋即時筆數） |
| 6 | **Multi-File Upload + 匯入確認卡** | 概念參考（21st 未標示授權） | 未標示授權 | **不抓原始碼**；於 `web/src/components/kb/upload-dropzone.tsx` 自研多檔拖曳進度列＋匯入抽取確認卡（當場改版本／生效日／移除） |
| 7 | **Prompt Suggestion**（主體框架 2） | `@ibelick/components/prompt-suggestion` (**Prompt Kit**) | MIT | 存入 `vendor-21st/ibelick__prompt-suggestion/`，移植至 `web/src/components/ai/prompt-suggestion.tsx`（空狀態四情境卡＋回答後追問建議） |
| 8 | **Prompt Input**（主體框架 2） | `@ibelick/components/prompt-input` (**Prompt Kit**) | MIT | 存入 `vendor-21st/ibelick__prompt-input/`，移植至 `web/src/components/ai/prompt-input.tsx`（自動長高、IME 安全 Enter 送出） |
| 9 | **Input Bar**（主體框架 3） | `@21st/components/input-bar` (**21st Agent Elements**) | MIT | 存入 `vendor-21st/21st__input-bar/`，移植至 `web/src/components/ai/composer-bar.tsx`（整合前文記憶膠囊 `Context Pills`、追問／獨立新題切換、快速匯入按鈕） |
| 10 | **Search Tool**（主體框架 3） | `@21st/components/search-tool` (**21st Agent Elements**) | MIT | 存入 `vendor-21st/21st__search-tool/`，移植至 `web/src/components/ai/search-progress.tsx`（即時顯示四階段檢索與版本查核進度） |
| 11 | **Thinking Tool**（主體框架 3） | `@21st/components/thinking-tool` (**21st Agent Elements**) | MIT | 存入 `vendor-21st/21st__thinking-tool/`，移植至 `web/src/components/ai/trace-inspector.tsx`（結構化 RRF 排名表、規則、程式檢查、分段耗時條與 Token） |
| 12 | **Source Citation Rail** | `@rmahammad/components/source-citation-rail` (Motiq) | MIT | 存入 `vendor-21st/rmahammad__source-citation-rail/`，移植至 `web/src/components/sources/source-citation-rail.tsx`（右欄核心依據軌道與雙向高亮） |
| 13 | **Inline Citation Pill & Carousel** | 概念參考（21st 未標示授權） | 未標示授權 | **不抓原始碼**；於 `web/src/components/ai/inline-citation.tsx` 自研同檔多切片聚合膠囊＋Radix Popover 左右摘錄切換與右欄定位 |
| 14 | **Sources Summary Bar** | 概念參考（21st 未標示授權） | 未標示授權 | **不抓原始碼**；於 `web/src/components/ai/sources-summary.tsx` 自研回答底部採用文件彙整列與窄螢幕抽屜觸發器 |
| 15 | **Document & PDF Grounding Viewer** | `@extend/components/bounding-box-citations` | MIT | 存入 `vendor-21st/extend__bounding-box-citations/`（僅存原始碼備查，不裝 `@glideapps` 等重型依賴），於 `web/src/components/sources/document-viewer.tsx` 實作章節條號定位高亮＋原生 PDF `#page=N` 雙模檢視與條文字詞級 Diff |
| 16 | **Version Evolution Timeline** | `@shadcnui-blocks/components/timeline-01` | MIT | 存入 `vendor-21st/shadcnui-blocks__timeline-01/`，移植至 `web/src/components/ui/version-timeline.tsx`（呈現生效、撤回、修改演進節點） |

---

## 五、三名 Hydrogen 子代理派工 Brief（依 `design-agent-brief`：只給約束、不給傾向）

### Hydrogen-1：後端機制擴充與 API 契約工程師
- **目標**：在不破壞既有 50 項單元測試與評測流程的前提下，完成第三節定義之 API 擴充與靜態資源託管。
- **不可違反**：
  - 既有 API 欄位名稱、型別、錯誤碼（如 `PATCH` 日期格式驗證 `422`、模型異常 `503`）與 NDJSON 事件格式（`progress` 四階段 `search/version/write/check` 與 `result`）100% 向後相容。
  - `/api/documents/{doc_id}/file` 讀取檔案路徑必須通過 `Path.resolve().is_relative_to(...)` 驗證，防止任何路徑穿越。
  - 所有資料庫讀寫透過 `docqa/store.py` 既有連線管理進行。
- **完成判準（可驗證）**：
  - `uv run pytest` 既有 50 項測試加上新增之 `tests/test_api_ux.py` 全數綠燈通過，且 `uv run ruff check docqa tests` 零警告。
  - `GET /api/health` 在 Ollama 未啟動時仍於 3 秒內回傳 HTTP 200 且 `ok: false, service_reachable: false`。
  - `GET /api/documents` 每筆皆含 `category`、`has_date`、`family_key`、`has_raw_file`、`relations`；`GET /api/documents/{id}` 回傳完整 `chunks`；`GET /api/documents/{id}/file` 可正確串流範例 PDF/MD 與新上傳檔案。
- **禁區**：
  - 不准修改 `docqa/versions.py`、`docqa/conflict.py`、`docqa/answer.py`、`docqa/verify.py`、`docqa/search.py` 的核心問答與評測判斷邏輯。
  - 不准碰觸 `web/` 或 `vendor-21st/` 目錄。
- **留白（agent 自行決定）**：
  - `samples/` 檔案查找快取方式、輔助函式拆分與 `test_api_ux.py` 測試案例組織方式由 agent 自行決定。

### Hydrogen-2：21st 元件擷取、資安審查與主體框架（Prompt Kit + Agent Elements）工程師
- **目標**：依 `21st` 與 `secteam` 規範擷取 12 項 MIT 元件至 `vendor-21st/` 並完成資安紀錄，且將主體框架（Prompt Kit + 21st Agent Elements + 骨架元件 + 聚合引用膠囊）移植為零外部依賴的共用 React 元件。
- **不可違反**：
  - 瀏覽 `https://21st.collectui.pro` 嚴格遵守 `/Users/yen/.claude/skills/21st/SKILL.md`：只開**單一** Orca 背景分頁（不加 `--focus`）、每頁間隔 ≥ 3.5 秒、不截圖、不點 Save/Remix/CLI/Copy prompt、結束必關閉該背景分頁、絕不動使用者正在瀏覽的 `http://127.0.0.1:8000/` 分頁。
  - 4 項「未標示授權」元件（#5、#6、#13、#14）**嚴禁抓取或照抄原始碼**，僅依本規格書互動契約自行撰寫。
  - 移植至 `web/src/components/ui/` 與 `web/src/components/ai/` 的所有檔案須在檔頭註明出處與授權，並徹底移除任何外部圖片網址、外部字型、`next/image`、`next-themes`。
  - 針對 `vendor-21st/` 執行 `/Users/yen/.claude/skills/secteam/secteam.py scan` 與危險 API 靜態檢查，將逐項審查結果寫入 `docs/security-21st.md`。
- **完成判準（可驗證）**：
  - `vendor-21st/` 內具備 12 個 MIT 元件子資料夾（各含原始 `.tsx` 與 `meta.json`），且 `docs/security-21st.md` 完整記錄掃描結論。
  - `web/src/components/ui/`（`sidebar-shell.tsx`, `resizable.tsx`, `version-timeline.tsx`）與 `web/src/components/ai/`（`prompt-suggestion.tsx`, `prompt-input.tsx`, `composer-bar.tsx`, `search-progress.tsx`, `trace-inspector.tsx`, `inline-citation.tsx`, `sources-summary.tsx`）全部符合 `web/src/types/api.ts` 型別且無 TypeScript 錯誤。
  - 所有互動按鈕高度 ≥ `28px`、具備 `aria-label` 與 `:focus-visible` 樣式，無任何 emoji 充當介面圖示（一律使用 Lucide / Tabler SVG）。
- **禁區**：
  - 不准執行未加 `--ignore-scripts` 的 `npm install`（套件已由主協調者預先安裝；若確需改動須回報）。
  - 不准碰觸 `docqa/`、`tests/`、`web/src/components/kb/`、`web/src/components/answer/`、`web/src/components/sources/`、`web/src/hooks/`、`web/src/App.tsx`。
- **留白（agent 自行決定）**：
  - 元件內部動畫曲線（須支援 `prefers-reduced-motion`）、子元件拆分與 Tailwind class 細節由 agent 自行決定。

### Hydrogen-3：三欄查證工作台、知識庫治理與四態回答視圖工程師
- **目標**：基於 `web/src/types/api.ts` 與主體框架元件契約，實作狀態管理 Hook、左欄知識庫治理、中欄四態漸進揭露回答視圖、右欄原文軌道與全文／PDF 雙模檢視器，以及頂層 `App.tsx` 組裝。
- **不可違反**：
  - 套用 **Caveat**、**Citations / References**、**Stream of Thought**、**Draft Mode + Verification**（匯入抽取確認卡）、**Editable Memory**（前文脈絡膠囊與獨立新題／追問切換）、**Analog Default**（點左欄文件無須透過 AI 即可在右欄閱讀切片全文與 PDF 原頁）。
  - `version`（版本差異）狀態下，預設只展開新舊文字有實質差異的對照項，未變動之附帶條文必須預設收合；提供「條文變更對照／版本演進時間軸／查詢與核對過程」三頁籤切換。
  - 所有文件檔名與原文內容一律以 React 純文字節點渲染，**嚴禁使用 `dangerouslySetInnerHTML`**，防止任何儲存型 XSS。
- **完成判準（可驗證）**：
  - 完成 `web/src/hooks/useDocQa.ts`、`web/src/components/kb/*`、`web/src/components/answer/*`、`web/src/components/sources/*` 與 `web/src/App.tsx`。
  - 桌機（`≥1024px`）呈現可收合與可拖曳調寬的三欄工作台；窄視窗（`<1024px`）自動將左欄文件庫與右欄原文轉為滑出抽屜（點擊句內引用自動開啟右欄抽屜並定位至對應 `source-{n}`）。
  - 雙向引用聯動成立：點中欄引用膠囊高亮右欄來源卡並捲動到位；點右欄來源卡高亮中欄引用該來源的句子。
- **禁區**：
  - 不准碰觸 `docqa/`、`tests/`、`vendor-21st/`、`web/src/components/ui/`、`web/src/components/ai/`。
  - 不准引入任何外部網路請求（僅能呼叫同源 `/api/*`）。
- **留白（agent 自行決定）**：
  - 色彩層次微調、卡片內距節奏、空狀態插畫 SVG 構圖與字詞級 Diff 演算法實作細節由 agent 自行決定。
