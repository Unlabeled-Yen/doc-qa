# 智慧文件問答與知識檢索系統

用自然語言問公司文件，回答會附上原文出處；文件不夠、互相矛盾或改過版時會直接說明，不硬給答案。
全部在自己的電腦上執行（Ollama），展示時不需要網路。「AI 新秀人才培育計畫」學員實作題目的原型。

![介面截圖](docs/images/version.png)

## 實測成績總覽

<!-- summary:start -->
測試環境：macOS（Apple Silicon、16GB 記憶體）、本機 Ollama（預設 `qwen3.5:4b`＋`bge-m3`）、虛構公司「岳澄感測」384 份文件（有效檢索池 2,860 段＋18 份 Wiki／統計彙整頁）：

| 評測項目 | 設定 | 嚴格全項通過 | 說明與原始紀錄 |
| --- | --- | --- | --- |
| **四情境基準題庫（24 題）** | 預設 `qwen3.5:4b` | **20 / 24**（中位數 13.6 秒） | 一般 6/6、跨文件 2/4、版本與矛盾 7/8、無解拒答 5/5、追問 0/1（未過 4 題事實結論皆正確，僅狀態或同內容雙來源檔名差異）；見 [測試報告](docs/test-report.md) |
| **核心展示題穩定度（8 組×5 次）** | 預設 `qwen3.5:4b` | **40 / 40**（中位數 6.8～10.5 秒） | 含現場拖曳匯入新公告前後各連跑 5 次；見 [`demo_stability_384.json`](eval/results/demo_stability_384.json) |
| **跨類別題庫（20 題）** | 預設 `qwen3.5:4b`（雙層 Hybrid） | **17 / 20（85%）** | 相較純 RAG 基準 **10 / 20（50%）** 提升 35 個百分點，有答案題檢索命中率 19 / 19（100%）；見 [雙層 Hybrid 對照報告](docs/eval-cross-20.md) |
| **跨類別題庫（8B＋精排＋試算）** | `qwen3:8b`＋Reranker＋Calculator | **16 / 20**（事實正確 **18 / 20 = 90%**） | 獨立隔離環境實測，攻克合約違約金確定性試算題；16GB 機器開精排中位數 75.5 秒；見 [隔離評測對照報告](docs/eval-isolated-comparison.md) |
| **第二組擴充驗證集（24 題）** | `qwen3:8b`＋雙層 Hybrid＋試算 | 首次盲測 **19 / 24（79.2%）** | 首次盲測後曾依 5 題失敗案例補強通用檢索與試算邊界，後續定位為回歸驗證集（不宣稱為最終盲測）；見 [測試報告](docs/test-report.md) |
<!-- summary:end -->

## 三步啟動

需要先安裝 [uv](https://docs.astral.sh/uv/) 和 [Ollama](https://ollama.com/)。前端已預先編譯成純靜態檔案放入 `docqa/static/`，**執行與展示時不需要安裝 Node.js**。只在 macOS（Apple Silicon、16GB 記憶體）測過，其他系統沒有測過。

```bash
# 1. 下載兩個模型（bge-m3 約 1.2 GB、qwen3.5:4b 約 4 GB）
ollama pull bge-m3 && ollama pull qwen3.5:4b

# 2. 安裝套件
uv sync

# 3. 啟動（第一次會自動匯入 384 份範例文件，建立向量索引約需 2.5～3 分鐘），然後開 http://127.0.0.1:8000
uv run python -m docqa yuecheng
```

### 兩個知識庫

| 指令 | 內容 |
| --- | --- |
| `uv run python -m docqa yuecheng` | 虛構公司「岳澄感測」的 384 份企業模擬知識庫（含 8 份多頁正式規章 PDF 與 376 份 MD，涵蓋行政辦法、公告、技術通報、產品規格、FAQ、會議與信件；主要展示） |
| `uv run python -m docqa blank` | 空白，匯入自己的文件 |

每個知識庫是 `var/` 底下獨立的 SQLite 檔，彼此不混用。加 `--reset` 清空後重新匯入範例（岳澄 384 份知識庫重算全部向量約需 3 分鐘；日常若只想移除新匯入的單一測試檔，直接在介面左欄點「修正版本資訊 → 移除」即可秒級完成），`--port 8001` 換埠號，`--model qwen3:8b` 可指定啟動時使用的生成模型。

公司名稱與內容皆為虛構測試資料。範例語料專屬的破冰範例題與 Wiki 分流規則獨立存放在 [`samples/profiles/yuecheng.json`](samples/profiles/yuecheng.json)，不寫死在核心程式裡。

## 能做什麼

- **多格式匯入與治理**：匯入 PDF、TXT、MD（可多選），保留檔名、頁碼、章節；重複檔案不重複建索引；掃描頁可用 OCR（需另裝 tesseract 與 `chi_tra` 語言包）；左欄支援依有效／改版／撤回草案篩選並即時修正版本與生效日。
- **雙層 Hybrid 檢索與時間戳覆寫（Delta Override）**：底層採用向量（`bge-m3`）＋ `BM25` ＋ `RRF` 混合檢索；上層透過 `docqa/wiki.py` 分流檢索跨文件主題彙整頁與預先計算的報表統計摘要頁。現場即時上傳的新公告只要生效日晚於彙整頁基準日，系統自動略過舊彙整頁、以最新一手原件為準。
- **選用獨立精排層（Cross-Encoder Reranker）**：設 `RERANK_ENABLED=true` 時以本機精排模型對粗排候選逐段重排；16GB 機器預設關閉以維持流暢速度，模型未下載或逾時皆自動降級回 RRF 排序。
- **逐句引用核對與確定性算術試算**：`verify.py` 以程式逐句檢查引用編號存在、數字與日期在引用原文找得到且單位不相衝突；遇到違約金、報銷等需要算術計算的題目，由獨立的 `calculator.py` 驗證每個運算元皆可溯源後，以 Python `ast` 四則運算白名單算出精確結果並與原文分開呈現。
- **四種回答狀態與模型動態切換**：有依據、版本差異（附條文差異標示與演進時間軸）、內容矛盾（並列原文不私自選邊）、資料不足；右上角可直接切換本機已下載的 Ollama 生成模型（自動卸載前一個模型釋放記憶體）。

## 測試、評測與前端重新編譯

```bash
uv run pytest                                                               # 102 項單元測試，完全離線、不需 Ollama
uv run ruff check .                                                         # Python 程式碼檢查
uv run python -m eval.run_eval --kb yuecheng --save eval/results/yuecheng_384.json
uv run python -m eval.run_eval --kb yuecheng --questions eval/questions_cross_20.json --reuse-db --save eval/results/yuecheng_cross_20_hybrid.json
uv run python -m eval.calibrate                                             # 量測拒答相似度門檻
uv run python -m eval.scale_test                                            # 400 份假文件的純程式耗時測試
```

若修改了 `web/src/` 前端原始碼，需重新編譯靜態檔至 `docqa/static/`（需要 Node.js `>= 20`）：

```bash
cd web
npm ci --ignore-scripts
npm run build
```

## 常見問題

| 狀況 | 處理 |
| --- | --- |
| 畫面顯示「連不上模型服務」 | 確認 Ollama 已啟動（`ollama serve` 或開啟 App） |
| 顯示「模型服務回傳錯誤 404」 | 模型還沒下載，執行上面的 `ollama pull` |
| 第一題特別慢 | 模型載入中；啟動指令會先暖機，請等到出現「已就緒」 |
| 一直很慢 | 關閉其他吃記憶體的程式；本專案的測量值與當時負載見測試報告 |
| `address already in use` | 加 `--port 8001` |
| PDF 匯入失敗，說沒有文字層 | 掃描檔需要 tesseract 繁中語言包 |
| 版本或日期抽錯了 | 左欄「修正版本資訊」改完儲存 |

要改用 OpenAI 相容的雲端服務：把 [`.env.example`](.env.example) 複製成 `.env` 填入網址、模型與金鑰（所有可調環境變數皆列於 `.env.example`）。**這條路徑沒有用真實金鑰測過**；向量一律使用本機 Ollama。

## 文件

- [系統架構與技術選型](docs/architecture.md)（架構決策紀錄在 [docs/adr/](docs/adr/)，功能擴充規格在 [docs/specs/](docs/specs/)）
- [UI/UX 與前後端機制規格書](docs/uiux-frontend-backend-spec.md)
- [20 題跨類別題庫：純 RAG vs. 雙層 Hybrid 對照報告](docs/eval-cross-20.md)
- [獨立隔離環境評測對照報告（純 RAG vs. 8B＋精排＋試算）](docs/eval-isolated-comparison.md)
- [測試驗證與系統限制](docs/test-report.md)
- [開發紀錄：遇到的問題與改善構想](docs/dev-log.md)
- [第三方聲明](THIRD_PARTY_NOTICES.md)

```
docqa/    parse chunk meta textnorm store ingest search rerank wiki profile versions conflict answer verify calculator pipeline present api
eval/     題目、評測與量測腳本
samples/  範例文件、Wiki/統計彙整頁、知識庫設定檔（profiles/）與現場展示公告產生腳本
web/      React + TypeScript + Tailwind CSS 前端原始碼（預先編譯至 docqa/static/，免裝 Node 即可執行）
tests/    離線單元測試
```

本專案使用 AI 工具輔助開發。
