# 0003　預設本機模型，關閉 thinking

**情境**：沒有雲端金鑰；展示要能離線。

**決定**：Ollama 上的 bge-m3 與 qwen3.5:4b，關閉 thinking，用 JSON schema 限定輸出格式。

**實測**：同一個短問題，關閉時約 5 到 9 秒，開啟時超過 70 秒且 1,500 個 token 內沒有寫出答案。

**雲端路徑**：`LLM_PROVIDER=openai` 可接任何 OpenAI 相容介面，但沒有用真實金鑰測試過。
