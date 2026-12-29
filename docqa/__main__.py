"""啟動指令：uv run python -m docqa [yuecheng|blank|任意名稱] [--port 8000]

每個知識庫是一個獨立的資料庫檔。--reset 清空後重新匯入範例。內建的範例知識庫第一次啟動時會自動匯入範例文件。
"""

import argparse
import re
import sys

import uvicorn

from . import config, llm, store
from .ingest import ingest, ingest_batch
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
    files = [
        p
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.suffix.lower() in config.ALLOWED_EXT and p.name.lower() != "readme.md"
    ]
    total = len(files)
    if total <= 20:
        for path in files:
            try:
                print(f"匯入 {path.name}：{ingest(path.name, path.read_bytes())['message']}", flush=True)
            except (ParseError, llm.LLMError) as exc:
                print(f"匯入 {path.name} 失敗：{exc}", flush=True)
        return
    print(f"首次建立「{config.KB}」索引，共 {total} 份文件（批次計算向量中）...", flush=True)
    added = failed = 0
    for start in range(0, total, 24):
        batch = [(p.name, p.read_bytes()) for p in files[start : start + 24]]
        try:
            res = ingest_batch(batch)
            added += sum(1 for r in res if r["status"] == "added")
        except (ParseError, llm.LLMError):
            for name, data in batch:
                try:
                    ingest(name, data)
                    added += 1
                except (ParseError, llm.LLMError) as exc:
                    failed += 1
                    print(f"匯入 {name} 失敗：{exc}", flush=True)
        done = min(start + 24, total)
        print(f"匯入進度：{done} / {total} 份（成功 {added}、失敗 {failed}）", flush=True)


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
    parser.add_argument("--provider", choices=["ollama", "openai"], help="指定模型服務（ollama / openai）")
    parser.add_argument("--model", help="覆寫預設推理模型（例如 qwen3:8b）")
    parser.add_argument("--reset", action="store_true", help="清空這個知識庫後重新匯入範例（回到初始狀態）")
    args = parser.parse_args()
    if args.provider:
        config.LLM_PROVIDER = args.provider
    if args.model:
        config.LLM_MODEL = args.model.strip()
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
