"""啟動指令：uv run python -m docqa [qingyu|yuecheng|blank|任意名稱] [--port 8000]

每個知識庫是一個獨立的資料庫檔。--reset 清空後重新匯入範例。內建的範例知識庫第一次啟動時會自動匯入範例文件。
"""

import argparse
import re
import sys

import uvicorn

from . import config, llm, store
from .ingest import ingest
from .parse import ParseError


def use(name: str) -> None:
    config.KB = name
    config.DB_PATH = config.DB_DIR / f"{name}.sqlite"


def seed() -> None:
    """範例知識庫是空的時候，把範例文件匯入。"""
    _, folder, _ = config.KNOWLEDGE_BASES.get(config.KB, ("", None, None))
    if folder is None or store.list_documents():
        return
    if not folder.is_dir():
        sys.exit(f"找不到範例資料夾 samples/{folder.name}/。")
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() in config.ALLOWED_EXT and path.name.lower() != "readme.md":
            try:
                print(f"匯入 {path.name}：{ingest(path.name, path.read_bytes())['message']}")
            except (ParseError, llm.LLMError) as exc:
                print(f"匯入 {path.name} 失敗：{exc}")


def warm_up() -> None:
    """先叫醒兩個模型，第一題才不會多等。失敗不擋啟動。"""
    try:
        llm.embed(["暖機"])
        llm.chat_json("回答 JSON。", "暖機", {"type": "object", "properties": {"ok": {"type": "boolean"}}})
        print("模型已暖機。")
    except llm.LLMError as exc:
        print(f"注意：{exc}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m docqa")
    parser.add_argument("kb", nargs="?", default=config.KB, help="知識庫名稱（預設 blank）")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reset", action="store_true", help="清空這個知識庫後重新匯入範例（回到初始狀態）")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", args.kb):
        sys.exit("知識庫名稱只能用英數字、底線和連字號。")
    use(args.kb)
    if args.reset:
        for doc in store.list_documents():
            store.delete_document(doc["id"])
        print("已清空知識庫。")
    warm_up()
    seed()
    print(f"知識庫「{args.kb}」已就緒：http://127.0.0.1:{args.port}")
    uvicorn.run("docqa.api:app", host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
