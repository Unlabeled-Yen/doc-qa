"""匯入流程：解析 → 抽版本資訊 → 切段 → 算向量 → 存檔。"""

from pathlib import Path

from . import llm, store
from .chunk import chunk
from .meta import extract
from .parse import check_upload, parse, strip_frontmatter


def index_text(title: str, heading: str, text: str) -> str:
    """建索引時把文件名和標題一起放進去，段落單獨看才知道在講什麼。"""
    return f"{title}\n{heading}\n{text}"


def ingest(filename: str, data: bytes) -> dict:
    name = Path(filename.replace("\\", "/")).name
    check_upload(name, data)
    sha256 = store.digest(data)
    existing = store.find_by_hash(sha256)
    if existing:
        return {
            "status": "duplicate",
            "filename": name,
            "doc_id": existing["id"],
            "message": f"內容與已匯入的「{existing['filename']}」完全相同，沒有重複建索引。",
        }
    lines, notes = parse(name, data)
    meta = extract(name, lines)
    chunks = chunk(strip_frontmatter(lines))
    vectors = llm.embed([index_text(meta["title"], c.heading, c.text) for c in chunks])
    doc_id = store.add_document(name, sha256, meta, notes, chunks, vectors)
    message = f"已匯入，切成 {len(chunks)} 段。" + "".join(notes)
    return {"status": "added", "filename": name, "doc_id": doc_id, "message": message}


def ingest_batch(items: list[tuple[str, bytes]]) -> list[dict]:
    """批次匯入多份文件：跨檔合併計算向量，大幅縮短大量文件初次建索引的時間。"""
    results: list[dict] = []
    pending: list[tuple[str, str, dict, list[str], list]] = []
    seen_sha: set[str] = set()
    for filename, data in items:
        name = Path(filename.replace("\\", "/")).name
        check_upload(name, data)
        sha256 = store.digest(data)
        existing = store.find_by_hash(sha256)
        if existing or sha256 in seen_sha:
            ref = existing["filename"] if existing else name
            results.append(
                {
                    "status": "duplicate",
                    "filename": name,
                    "doc_id": existing["id"] if existing else None,
                    "message": f"內容與已匯入的「{ref}」完全相同，沒有重複建索引。",
                }
            )
            continue
        seen_sha.add(sha256)
        lines, notes = parse(name, data)
        meta = extract(name, lines)
        chunks = chunk(strip_frontmatter(lines))
        pending.append((name, sha256, meta, notes, chunks))
    if not pending:
        return results
    all_texts = [index_text(meta["title"], c.heading, c.text) for _, _, meta, _, chunks in pending for c in chunks]
    all_vectors = llm.embed(all_texts)
    offset = 0
    for name, sha256, meta, notes, chunks in pending:
        end = offset + len(chunks)
        doc_id = store.add_document(name, sha256, meta, notes, chunks, all_vectors[offset:end])
        offset = end
        message = f"已匯入，切成 {len(chunks)} 段。" + "".join(notes)
        results.append({"status": "added", "filename": name, "doc_id": doc_id, "message": message})
    return results
