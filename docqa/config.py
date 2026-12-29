"""設定：所有可調的值集中在這裡。

為什麼：換模型、改門檻時只改一個地方；金鑰只從環境變數或 .env 讀，不寫進程式。
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.split("#")[0].strip())


_load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").rstrip("/")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5:4b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")
LLM_NUM_CTX = int(os.getenv("LLM_NUM_CTX", "6144"))
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "180"))
MAX_MODEL_PASSAGES = int(os.getenv("MAX_MODEL_PASSAGES", "10"))
MAX_MODEL_CHARS = int(os.getenv("MAX_MODEL_CHARS", "7500"))
PURE_RAG = os.getenv("DOCQA_PURE_RAG", "").lower() in ("1", "true", "yes")

# 知識庫：一個名稱一個 SQLite 檔，彼此完全分開
KNOWLEDGE_BASES = {
    "yuecheng": ("岳澄感測（範例）", ROOT / "samples" / "yuecheng", ROOT / "eval" / "questions_yuecheng.json"),
    "blank": ("空白（匯入自己的文件）", None, None),
}
# 雙層 Hybrid 上層知識庫（LLM Wiki 主題頁＋程式計算之 ERP 統計摘要頁）
WIKI_DIRS = {
    "yuecheng": ROOT / "samples" / "yuecheng-wiki",
}
# 知識庫專屬設定（範例題、Wiki 分流規則），見 docqa/profile.py
KB_PROFILES = {
    "yuecheng": ROOT / "samples" / "profiles" / "yuecheng.json",
}
KB = os.getenv("DOCQA_KB", "blank")
DB_DIR = ROOT / "var"
DB_PATH = DB_DIR / f"{KB}.sqlite"

MAX_FILE_MB = 10
MAX_FILES_PER_UPLOAD = 20  # 一次上傳最多幾個檔
MAX_HISTORY_CHARS = 300  # 追問時每則前文最多幾個字
MAX_PAGES = 100
ALLOWED_EXT = {".pdf", ".txt", ".md"}

CHUNK_CHARS = 1000  # 一段最多幾個字（起點值，再用本案評測確認）
CHUNK_OVERLAP = 100  # 過長的章節切開時，下一段重複前一句（不超過這個字數）
TOP_K = 8  # 交給模型的段落數
SECOND_HOP = 3  # 編號類問題的第二輪檢索最多多帶幾段
VECTOR_KEEP = 3  # 向量前幾名一定保留：換句話說的問法字面完全沒重疊，只靠 RRF 會被擠掉
RRF_K = 60  # RRF 常數，沿用原論文的 60
MIN_VECTOR_SCORE = 0.50  # 低於此相似度直接拒答；數值由 eval/calibrate.py 量得
PAIR_SIMILARITY = 0.70  # 兩句話相似到可能在講同一件事
CALCULATOR_ENABLED = os.getenv("CALCULATOR_ENABLED", "true").lower() in ("1", "true", "yes")
RERANK_ENABLED = os.getenv("RERANK_ENABLED", "false").lower() in ("1", "true", "yes")
RERANK_MODEL = os.getenv("RERANK_MODEL", "dengcao/Qwen3-Reranker-0.6B:Q8_0")
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "10"))
RERANK_TIMEOUT = int(os.getenv("RERANK_TIMEOUT", "30"))
