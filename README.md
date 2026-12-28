# 智慧文件問答與知識檢索系統

用自然語言問公司文件，回答會附上原文出處；文件不夠、互相矛盾或改過版時會直接說明，不硬給答案。
全部在自己的電腦上執行（Ollama），展示時不需要網路。「AI 新秀人才培育計畫」學員實作題目的原型。

![介面截圖](docs/images/version.png)

## 四種情境實測

<!-- summary:start -->
於 macOS（Apple Silicon、16GB 記憶體）、本機 Ollama（`qwen3.5:4b`＋`bge-m3`）實測：

| 情境 | 岳澄感測（24 題） | 青嶼精密（26 題） |
| --- | --- | --- |
| 一般文件內容查詢 | 6 / 6 | 5 / 6 |
| 跨文件資訊整合查詢 | 5 / 6 | 4 / 5 |
| 文件內容衝突或版本更新（含改版、公告修改／撤回、矛盾） | 7 / 7 | 8 / 8 |
| 文件中不存在答案的問題 | 5 / 5 | 6 / 6 |
| 多輪追問 | — | 0 / 1 |
| **合計** | **23 / 24**（中位數 9.2 秒） | **23 / 26**（中位數 9.4 秒） |

展示核心題（含現場匯入公告前後）各連跑 5 次全部 5 / 5 通過（40 / 40），通用規則補強後再抽驗亦全數通過。
<!-- summary:end -->

題目與逐題結果見 [測試報告](docs/test-report.md)。

## 三步啟動

需要先安裝 [uv](https://docs.astral.sh/uv/) 和 [Ollama](https://ollama.com/)。只在 macOS（Apple Silicon、16GB 記憶體）測過，其他系統沒有測過。

```bash
# 1. 下載兩個模型（bge-m3 約 1.2 GB、qwen3.5:4b 約 4 GB）
ollama pull bge-m3 && ollama pull qwen3.5:4b

# 2. 安裝套件
uv sync

# 3. 啟動（第一次會自動匯入範例文件），然後開 http://127.0.0.1:8000
uv run python -m docqa yuecheng
```

### 三個知識庫

| 指令 | 內容 |
| --- | --- |
| `uv run python -m docqa yuecheng` | 虛構公司「岳澄感測」的製造現場文件（主要展示） |
| `uv run python -m docqa qingyu` | 虛構公司「青嶼精密」的行政規章（換一家公司也能用） |
| `uv run python -m docqa blank` | 空白，匯入自己的文件 |

每個知識庫是 `var/` 底下獨立的 SQLite 檔，彼此不混用。加 `--reset` 清空後重新匯入範例，`--port 8001` 換埠號。

公司名稱與內容皆為虛構。「岳澄感測」的製造業情境構想受先前課程練習啟發，文件由本專案重新撰寫。

## 能做什麼

- 匯入 PDF、TXT、MD（可多選），保留檔名、頁碼、章節；重複的檔不重建索引；掃描頁可用 OCR（需另裝 tesseract 與 `chi_tra` 語言包）。
- 向量（bge-m3）加 BM25 混合檢索，畫面可看到每段的名次。
- 逐句附來源；程式檢查引用編號存在、數字與日期在引用段落找得到。
- 四種狀態：有依據、版本差異、內容矛盾、資料不足。
- 多輪追問、回應時間分段與 token 數（在「查詢過程」）。

## 測試與評測

```bash
uv run pytest                                                          # 單元測試，不需要 Ollama
uv run ruff check .
uv run python -m eval.run_eval --kb yuecheng --save eval/results/yuecheng_r4.json  # 24 題，逐題存檔並更新報告
uv run python -m eval.run_eval --kb qingyu --save eval/results/round7.json         # 26 題（中斷可加 --resume 續跑）
uv run python -m eval.calibrate                                        # 量拒答門檻
uv run python -m eval.scale_test                                       # 400 份假文件的速度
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

要改用 OpenAI 相容的雲端服務：把 `.env.example` 複製成 `.env` 填入網址、模型與金鑰。**這條路徑沒有用真實金鑰測過**；向量仍使用本機 Ollama。

## 文件

- [系統架構與技術選型](docs/architecture.md)（決策紀錄在 [docs/adr/](docs/adr/)）
- [測試驗證與系統限制](docs/test-report.md)
- [開發紀錄：遇到的問題與改善構想](docs/dev-log.md)

```
docqa/    parse chunk meta textnorm store ingest search versions conflict answer verify pipeline present api
eval/     題目、評測與量測腳本
samples/  範例文件與產生腳本
tests/    單元測試
```

本專案使用 AI 工具輔助開發。
