"""網頁 API：上傳、文件清單、修正版本資訊、提問。介面是同一個服務送出的單頁 HTML。"""

import json
import logging
import mimetypes
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import config, llm, profile, store, versions, wiki
from .ingest import ingest
from .parse import ParseError
from .pipeline import Index, ask

app = FastAPI(title="智慧文件問答與知識檢索系統")

# 整個上傳請求的大小上限：單檔上限 × 檔數，再留一點 multipart 標頭的空間
MAX_REQUEST_BYTES = config.MAX_FILE_MB * 1024 * 1024 * config.MAX_FILES_PER_UPLOAD + 1024 * 1024


@app.middleware("http")
async def guard_requests(request: Request, call_next):
    """本機服務的兩道基本防護。

    1. 擋跨站請求：瀏覽器從別的網站對 localhost 送出的 POST／PATCH／DELETE 會帶上不同的 Origin，直接拒絕。
    2. 請求太大時在讀取內容前就拒絕，避免先把整包寫進暫存檔。
    """
    if request.method in ("POST", "PATCH", "PUT", "DELETE"):
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host", ""):
            return JSONResponse(status_code=403, content={"detail": "不接受跨站請求"})
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_REQUEST_BYTES:
            return JSONResponse(status_code=413, content={"detail": "上傳內容太大"})
    return await call_next(request)

STATIC_DIR = Path(__file__).parent / "static"
PAGE = STATIC_DIR / "index.html"
ASSETS_DIR = STATIC_DIR / "assets"

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}

GENERIC_STARTERS: list[dict[str, str]] = [
    {
        "category": "grounded",
        "badge": "✓ 規章內容查詢",
        "question": "目前知識庫中的主要規定與申請條件有哪些？",
        "hint": "根據已匯入文件的有效條文彙整重點與出處",
    },
    {
        "category": "version",
        "badge": "↻ 版本與公告比對",
        "question": "有哪些規定曾經改版或被公告修改過？差異為何？",
        "hint": "自動依生效日與修改公告關係比對新舊條文",
    },
    {
        "category": "conflict",
        "badge": "⇄ 潛在矛盾檢查",
        "question": "不同文件對同一事項的期限或金額標準有一致嗎？",
        "hint": "若無版本先後可供裁決，系統會並列原文不擅自選邊",
    },
    {
        "category": "insufficient",
        "badge": "－ 邊界查核測試",
        "question": "文件沒有寫到的例外情況或未收錄項目該怎麼辦？",
        "hint": "查無足夠依據時誠實說明缺少資料，絕不臆測",
    },
]


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    history: list[Annotated[str, Field(max_length=config.MAX_HISTORY_CHARS)]] = Field(
        default_factory=list, max_length=10
    )


class Meta(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    version: str | None = Field(default=None, max_length=20)
    effective_date: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    announce_date: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    status: str | None = Field(default=None, pattern=r"^(void|draft)?$")


class ModelSwitch(BaseModel):
    model: str = Field(default="", max_length=120)


def _upload_dir() -> Path:
    """上傳的原始檔跟資料庫放在同一個資料夾底下。"""
    return config.DB_PATH.parent / "uploads" / config.KB


def _sample_dir() -> Path | None:
    entry = config.KNOWLEDGE_BASES.get(config.KB)
    return entry[1] if entry and len(entry) > 1 else None


def _sample_file_map(sample_dir: Path | None) -> dict[str, Path]:
    if sample_dir is None or not sample_dir.is_dir():
        return {}
    root = sample_dir.resolve()
    mapping: dict[str, Path] = {}
    for path in sorted(sample_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in config.ALLOWED_EXT:
            resolved = path.resolve()
            if resolved.is_relative_to(root):
                mapping.setdefault(path.name, resolved)
    return mapping


def _resolve_raw_file(doc_id: int, filename: str, sample_map: dict[str, Path] | None = None) -> Path | None:
    upload_dir = _upload_dir()
    if upload_dir.is_dir():
        upload_root = upload_dir.resolve()
        ext = Path(filename).suffix.lower()
        exts = [ext] if ext in config.ALLOWED_EXT else []
        exts += [e for e in config.ALLOWED_EXT if e != ext]
        for candidate_ext in exts:
            candidate = (upload_dir / f"{doc_id}{candidate_ext}").resolve()
            if candidate.is_relative_to(upload_root) and candidate.is_file():
                return candidate

    sample_dir = _sample_dir()
    if sample_dir is not None and sample_dir.is_dir():
        safe_name = Path(filename.replace("\\", "/")).name
        if safe_name and safe_name == filename and Path(safe_name).suffix.lower() in config.ALLOWED_EXT:
            sample_root = sample_dir.resolve()
            mapping = _sample_file_map(sample_dir) if sample_map is None else sample_map
            matched = mapping.get(safe_name)
            if matched is not None:
                resolved = matched.resolve()
                if resolved.is_relative_to(sample_root) and resolved.is_file():
                    return resolved
    return None


def _doc_category(doc_id: int, state: dict) -> str:
    if doc_id in state["void"] or doc_id in state["revoked"]:
        return "void"
    if doc_id in state["drafts"]:
        return "draft"
    if doc_id in state["pending"]:
        return "pending"
    if doc_id in state["superseded"]:
        return "superseded"
    if any(a["source"] == doc_id or a["target"] == doc_id for a in state["amendments"]):
        return "amended"
    return "active"


def _doc_relations(doc_id: int, index: Index) -> list[dict]:
    state, docs = index.state, index.docs
    raw_rels: list[tuple[str, int]] = []
    if doc_id in state["superseded"]:
        raw_rels.append(("superseded_by", state["superseded"][doc_id]))
    for old_id, new_id in state["superseded"].items():
        if new_id == doc_id:
            raw_rels.append(("supersedes", old_id))
    if doc_id in state["revoked"]:
        raw_rels.append(("revoked_by", state["revoked"][doc_id]))
    for old_id, by_id in state["revoked"].items():
        if by_id == doc_id:
            raw_rels.append(("revokes", old_id))
    for amendment in state["amendments"]:
        if amendment["source"] == doc_id:
            kind = "corrects" if amendment["kind"] == "correct" else "amends"
            raw_rels.append((kind, amendment["target"]))
        if amendment["target"] == doc_id:
            raw_rels.append(("amended_by", amendment["source"]))

    seen: set[tuple[str, int]] = set()
    out: list[dict] = []
    for kind, other_id in raw_rels:
        if (kind, other_id) in seen or other_id not in docs:
            continue
        seen.add((kind, other_id))
        other = docs[other_id]
        out.append({"kind": kind, "doc_id": other_id, "title": other["title"], "filename": other["filename"]})
    return out


def _format_doc(doc_id: int, index: Index, sample_map: dict[str, Path] | None = None) -> dict:
    state, docs = index.state, index.docs
    doc = docs[doc_id]
    tags = []
    if doc_id in state["superseded"]:
        tags.append(f"舊版（現行：{docs[state['superseded'][doc_id]]['filename']}）")
    if doc_id in state["pending"]:
        tags.append("尚未生效")
    if doc_id in state["revoked"]:
        tags.append(f"已被《{docs[state['revoked'][doc_id]]['title']}》撤回")
    if doc_id in state["void"]:
        tags.append("已廢止或撤回，不作依據")
    if doc_id in state["drafts"]:
        tags.append("草案／提案，不作依據")
    if any(doc_id in group for group in state["unordered"]):
        tags.append("同名文件無法判斷新舊")
    verbs = {"amend": "修改", "correct": "更正"}
    for a in state["amendments"]:
        if a["source"] == doc_id:
            tags.append(f"{verbs[a['kind']]}《{docs[a['target']]['title']}》")
    return doc | {
        "tags": sorted(set(tags)),
        "category": _doc_category(doc_id, state),
        "has_date": bool(doc["effective_date"] or doc["announce_date"]),
        "family_key": versions.title_key(doc["title"]),
        "has_raw_file": _resolve_raw_file(doc_id, doc["filename"], sample_map) is not None,
        "relations": _doc_relations(doc_id, index),
    }


@app.get("/")
def home():
    return FileResponse(PAGE)


@app.get("/assets/{asset_path:path}")
def asset(asset_path: str):
    if not ASSETS_DIR.is_dir():
        raise HTTPException(status_code=404, detail="找不到靜態資源")
    assets_root = ASSETS_DIR.resolve()
    target = (assets_root / asset_path).resolve()
    if not target.is_relative_to(assets_root) or not target.is_file():
        raise HTTPException(status_code=404, detail="找不到靜態資源")
    media_type, _ = mimetypes.guess_type(target.name)
    return FileResponse(target, media_type=media_type or "application/octet-stream")


@app.get("/api/info")
def info():
    name = config.KNOWLEDGE_BASES.get(config.KB, (config.KB,))[0]
    index = Index.current()
    doc_count = len(index.docs)
    wiki_docs = wiki.list_wiki_documents()
    starters = profile.current().get("starters") or (GENERIC_STARTERS if doc_count > 0 else [])
    return {
        "kb": config.KB,
        "name": name,
        "model": config.LLM_MODEL,
        "embed_model": config.EMBED_MODEL,
        "provider": config.LLM_PROVIDER,
        "doc_count": doc_count,
        "wiki_count": len(wiki_docs),
        "active_chunk_count": len(index.active_ids),
        "starters": starters,
    }


@app.get("/api/models")
def models():
    return {
        "current": config.LLM_MODEL,
        "provider": config.LLM_PROVIDER,
        "models": llm.list_available_models(),
    }


@app.post("/api/model")
def switch_model(body: ModelSwitch):
    """切換本機 Ollama 的生成模型（全服務共用一個設定）；雲端模式請改 .env。"""
    target = body.model.strip()
    if not target:
        raise HTTPException(status_code=400, detail="請指定要切換的模型名稱")
    if config.LLM_PROVIDER != "ollama":
        raise HTTPException(status_code=400, detail="目前使用 OpenAI 相容服務，請在 .env 設定 LLM_MODEL")
    available = [m["name"] for m in llm.list_ollama_models()]
    if not llm.model_installed(target, available):
        raise HTTPException(status_code=400, detail=f"找不到可用的本機模型：{target}")
    old_model = config.LLM_MODEL
    if old_model and old_model != target:
        llm.unload_model(old_model)
    config.LLM_MODEL = target
    return info()


@app.get("/api/health")
def health():
    provider = config.LLM_PROVIDER
    llm_model = config.LLM_MODEL
    embed_model = config.EMBED_MODEL
    status = {"provider": provider, "llm_model": llm_model, "embed_model": embed_model}

    # 向量一律用本機 Ollama，不論生成模型走哪條路都要檢查
    installed = llm.ollama_model_names()
    ollama_up = installed is not None
    embed_ready = ollama_up and llm.model_installed(embed_model, installed)

    if provider == "openai":
        configured = bool(config.OPENAI_BASE_URL and config.OPENAI_API_KEY and llm_model)
        ok = configured and embed_ready
        if not configured:
            message = "尚未設定 OPENAI_BASE_URL、OPENAI_API_KEY 或 LLM_MODEL"
        elif not ollama_up:
            message = "OpenAI 相容服務已設定，但向量模型需要本機 Ollama，請確認已執行 ollama serve"
        elif not embed_ready:
            message = f"缺少本機向量模型：{embed_model}（請執行 ollama pull {embed_model}）"
        else:
            message = "OpenAI 相容服務設定已就緒，本機向量模型已就緒"
        return status | {
            "ok": ok,
            "service_reachable": configured,
            "llm_ready": configured,
            "embed_ready": embed_ready,
            "message": message,
        }

    if not ollama_up:
        return status | {
            "ok": False,
            "service_reachable": False,
            "llm_ready": False,
            "embed_ready": False,
            "message": "連不上本機 Ollama 服務，請確認已執行 ollama serve",
        }
    llm_ready = llm.model_installed(llm_model, installed)
    ok = llm_ready and embed_ready
    missing = [m for m, ready in ((embed_model, embed_ready), (llm_model, llm_ready)) if not ready]
    message = (
        "本機離線模型已就緒" if ok else f"缺少本機模型：{'、'.join(missing)}（請執行 ollama pull {' '.join(missing)}）"
    )
    return status | {
        "ok": ok,
        "service_reachable": True,
        "llm_ready": llm_ready,
        "embed_ready": embed_ready,
        "message": message,
    }


@app.post("/api/documents")
def upload(files: list[UploadFile] = File(...)):
    if len(files) > config.MAX_FILES_PER_UPLOAD:
        raise HTTPException(status_code=400, detail=f"一次最多上傳 {config.MAX_FILES_PER_UPLOAD} 個檔案")
    results = []
    for file in files:
        name = Path((file.filename or "未命名").replace("\\", "/")).name
        try:
            data = file.file.read(config.MAX_FILE_MB * 1024 * 1024 + 1)
            res = ingest(name, data)
            doc_id = res.get("doc_id")
            if res["status"] == "added" and doc_id is not None:
                try:
                    _save_raw_file(doc_id, name, data)
                except OSError:
                    store.delete_document(doc_id)  # 原檔存不下來就不要留下半套資料
                    raise
            results.append(res)
        except (ParseError, llm.LLMError) as exc:
            results.append({"status": "error", "filename": name, "message": str(exc)})
        except Exception:  # 一個檔案出錯不能影響其他檔
            logging.exception("匯入失敗：%s", name)
            results.append({"status": "error", "filename": name, "message": "處理時發生錯誤，已略過這個檔案。"})

    # 全部匯入完才重建一次索引，再附上每個檔的完整欄位給匯入確認卡
    index = Index.current()
    sample_map = _sample_file_map(_sample_dir())
    for res in results:
        doc_id = res.get("doc_id")
        if res["status"] in ("added", "duplicate") and doc_id in index.docs:
            res["doc"] = _format_doc(doc_id, index, sample_map)
    return results


def _save_raw_file(doc_id: int, name: str, data: bytes) -> None:
    ext = Path(name).suffix.lower()
    if ext not in config.ALLOWED_EXT:
        return
    upload_dir = _upload_dir()
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = (upload_dir / f"{doc_id}{ext}").resolve()
    if target.is_relative_to(upload_dir.resolve()):
        target.write_bytes(data)


@app.get("/api/documents")
def documents(include_wiki: bool = False):
    index = Index.current()
    sample_map = _sample_file_map(_sample_dir())
    primary = [_format_doc(doc_id, index, sample_map) for doc_id in index.docs]
    return [*wiki.list_wiki_documents(), *primary] if include_wiki else primary


@app.get("/api/wiki")
def wiki_documents():
    return wiki.list_wiki_documents()


@app.get("/api/documents/{doc_id}")
def document_detail(doc_id: int):
    if doc_id < 0:
        wdoc = wiki.get_wiki_document(doc_id)
        if wdoc is None:
            raise HTTPException(status_code=404, detail="找不到 Wiki 頁面")
        return {k: v for k, v in wdoc.items() if k != "_path"}
    index = Index.current()
    if doc_id not in index.docs:
        raise HTTPException(status_code=404, detail="找不到文件")
    return _format_doc(doc_id, index) | {"chunks": store.get_document_chunks(doc_id)}


@app.get("/api/documents/{doc_id}/file")
def document_file(doc_id: int):
    if doc_id < 0:
        wdoc = wiki.get_wiki_document(doc_id)
        wiki_root = config.WIKI_DIRS.get(config.KB)
        if wdoc is None or wiki_root is None:
            raise HTTPException(status_code=404, detail="找不到 Wiki 原始檔案")
        wpath = wdoc["_path"].resolve()
        if not wpath.is_relative_to(wiki_root.resolve()) or not wpath.is_file():
            raise HTTPException(status_code=404, detail="找不到 Wiki 原始檔案")
        return FileResponse(wpath, media_type=MEDIA_TYPES[".md"], headers={"Content-Disposition": "inline"})
    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="找不到文件")
    path = _resolve_raw_file(doc_id, doc["filename"])
    if path is None:
        raise HTTPException(status_code=404, detail="找不到原始檔案")
    media_type = MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type, headers={"Content-Disposition": "inline"})


@app.patch("/api/documents/{doc_id}")
def edit(doc_id: int, meta: Meta):
    if store.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="找不到文件")
    store.update_meta(doc_id, meta.model_dump(exclude_none=True))
    return {"ok": True}


@app.delete("/api/documents/{doc_id}")
def remove(doc_id: int):
    if store.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="找不到文件")
    store.delete_document(doc_id)
    upload_dir = _upload_dir()
    if upload_dir.is_dir():
        upload_root = upload_dir.resolve()
        for path in upload_dir.glob(f"{doc_id}.*"):
            resolved = path.resolve()
            if resolved.is_relative_to(upload_root) and resolved.is_file():
                resolved.unlink(missing_ok=True)
    return {"ok": True}


@app.post("/api/ask")
def question(body: Question):
    """一行一個 JSON 事件，讓介面能顯示進度。"""

    def stream():
        try:
            for event in ask(body.question.strip(), body.history):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except llm.LLMError as exc:
            yield json.dumps({"type": "error", "message": str(exc)}, ensure_ascii=False) + "\n"
        except Exception:  # 細節留在伺服器日誌，畫面只給看得懂的話
            logging.exception("提問處理失敗")
            message = "系統發生未預期的錯誤，細節請看啟動服務的終端機。"
            yield json.dumps({"type": "error", "message": message}, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.exception_handler(llm.LLMError)
def llm_error(_, exc: llm.LLMError):
    return JSONResponse(status_code=503, content={"message": str(exc)})
