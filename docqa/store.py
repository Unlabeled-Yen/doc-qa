"""儲存：文件、段落、向量和問答紀錄都放在一個 SQLite 檔。

為什麼用 SQLite：不用另外架服務。原型只有幾百段，向量存成二進位、查詢時全部載入即可。
段落到數十萬筆、或多人同時寫入時，才需要換向量資料庫。
"""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from . import config
from .chunk import Chunk

SCHEMA = """
CREATE TABLE IF NOT EXISTS docs(
  id INTEGER PRIMARY KEY, filename TEXT, sha256 TEXT UNIQUE, title TEXT, version TEXT,
  effective_date TEXT, announce_date TEXT, doc_no TEXT, status TEXT DEFAULT '', notes TEXT,
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY, doc_id INTEGER, seq INTEGER, heading TEXT, clause INTEGER,
  page INTEGER, page_end INTEGER, text TEXT, vector BLOB);
CREATE TABLE IF NOT EXISTS logs(
  id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, question TEXT, status TEXT,
  timing TEXT, tokens TEXT);
CREATE TABLE IF NOT EXISTS revision(n INTEGER);
"""
META_FIELDS = ("title", "version", "effective_date", "announce_date", "doc_no", "status")
_initialized_dbs: set[tuple[Path, int]] = set()


@contextmanager
def connect():
    db_path = config.DB_PATH.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        stat = db_path.stat()
        cache_key = (db_path, stat.st_ino)
        if stat.st_size == 0 or cache_key not in _initialized_dbs:
            connection.executescript(SCHEMA)
            _initialized_dbs.add((db_path, db_path.stat().st_ino))
        with connection:
            yield connection
    finally:
        connection.close()


def _bump(db) -> None:
    """文件有任何變動就遞增版本號，讓問答端知道快取要重建。"""
    row = db.execute("SELECT COALESCE(MAX(n), 0) + 1 AS next_n FROM revision").fetchone()
    db.execute("DELETE FROM revision")
    db.execute("INSERT INTO revision(n) VALUES (?)", (row["next_n"],))


def revision() -> int:
    with connect() as db:
        row = db.execute("SELECT n FROM revision").fetchone()
    return row["n"] if row else 0


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_by_hash(sha256: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM docs WHERE sha256=?", (sha256,)).fetchone()
    return dict(row) if row else None


def add_document(
    filename: str, sha256: str, meta: dict, notes: list[str], chunks: list[Chunk], vectors: np.ndarray
) -> int:
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO docs(filename,sha256,title,version,effective_date,announce_date,doc_no,status,notes) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (filename, sha256, *(meta[f] for f in META_FIELDS), json.dumps(notes, ensure_ascii=False)),
        )
        doc_id = cursor.lastrowid
        db.executemany(
            "INSERT INTO chunks(doc_id,seq,heading,clause,page,page_end,text,vector) VALUES(?,?,?,?,?,?,?,?)",
            [
                (doc_id, i, c.heading, c.clause, c.page, c.page_end, c.text, v.astype(np.float32).tobytes())
                for i, (c, v) in enumerate(zip(chunks, vectors, strict=True))
            ],
        )
        _bump(db)
    return doc_id


def list_documents() -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT d.*, COUNT(c.id) AS chunk_count FROM docs d LEFT JOIN chunks c ON c.doc_id=d.id "
            "GROUP BY d.id ORDER BY d.id"
        ).fetchall()
    return [dict(r) | {"notes": json.loads(r["notes"] or "[]")} for r in rows]


def get_document(doc_id: int) -> dict | None:
    with connect() as db:
        row = db.execute(
            "SELECT d.*, COUNT(c.id) AS chunk_count FROM docs d LEFT JOIN chunks c ON c.doc_id=d.id "
            "WHERE d.id=? GROUP BY d.id",
            (doc_id,),
        ).fetchone()
    return (dict(row) | {"notes": json.loads(row["notes"] or "[]")}) if row else None


def get_document_chunks(doc_id: int) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT id, seq, heading, clause, page, page_end, text FROM chunks WHERE doc_id=? ORDER BY seq",
            (doc_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_meta(doc_id: int, fields: dict) -> None:
    changes = {k: str(v).strip() for k, v in fields.items() if k in META_FIELDS and v is not None}
    if not changes:
        return
    with connect() as db:
        assignments = ",".join(f"{k}=?" for k in changes)  # 欄位名稱來自固定清單
        db.execute(f"UPDATE docs SET {assignments} WHERE id=?", (*changes.values(), doc_id))
        _bump(db)


def delete_document(doc_id: int) -> None:
    with connect() as db:
        db.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
        db.execute("DELETE FROM docs WHERE id=?", (doc_id,))
        _bump(db)


def load_chunks() -> tuple[list[dict], np.ndarray]:
    with connect() as db:
        rows = db.execute("SELECT * FROM chunks ORDER BY doc_id, seq").fetchall()
    chunks = [{k: r[k] for k in r.keys() if k != "vector"} for r in rows]
    if not rows:
        return [], np.zeros((0, 1), dtype=np.float32)
    return chunks, np.stack([np.frombuffer(r["vector"], dtype=np.float32) for r in rows])


def log_query(question: str, status: str, timing: dict, tokens: dict) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO logs(question,status,timing,tokens) VALUES(?,?,?,?)",
            (question, status, json.dumps(timing), json.dumps(tokens)),
        )
