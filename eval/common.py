"""評測共用：用一個全新的暫存資料庫匯入指定資料夾，不影響你平常用的資料。"""

import tempfile
from pathlib import Path

from docqa import config
from docqa.ingest import ingest, ingest_batch


def fresh_index(folder: Path = config.KNOWLEDGE_BASES["yuecheng"][1]) -> None:
    config.DB_PATH = Path(tempfile.mkdtemp(prefix="docqa-eval-")) / "eval.sqlite"
    files = [
        p
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.suffix.lower() in config.ALLOWED_EXT and p.name.lower() != "readme.md"
    ]
    total = len(files)
    if total <= 25:
        for path in files:
            result = ingest(path.name, path.read_bytes())
            print(f"  匯入 {path.name}：{result['message']}", flush=True)
        return
    for start in range(0, total, 32):
        ingest_batch([(p.name, p.read_bytes()) for p in files[start : start + 32]])
        done = min(start + 32, total)
        if done % 64 == 0 or done == total:
            print(f"  匯入進度：{done} / {total} 份", flush=True)
