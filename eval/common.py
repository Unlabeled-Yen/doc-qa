"""評測共用：用一個全新的暫存資料庫匯入指定資料夾，不影響你平常用的資料。"""

import tempfile
from pathlib import Path

from docqa import config
from docqa.ingest import ingest


def fresh_index(folder: Path = config.KNOWLEDGE_BASES["qingyu"][1]) -> None:
    config.DB_PATH = Path(tempfile.mkdtemp(prefix="docqa-eval-")) / "eval.sqlite"
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() in config.ALLOWED_EXT and path.name.lower() != "readme.md":
            result = ingest(path.name, path.read_bytes())
            print(f"  匯入 {path.name}：{result['message']}")
