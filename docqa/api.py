"""網頁 API：上傳、文件清單、修正版本資訊、提問。介面是同一個服務送出的單頁 HTML。"""

import json
import logging
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import config, llm, store
from .ingest import ingest
from .parse import ParseError
from .pipeline import Index, ask

app = FastAPI(title="智慧文件問答與知識檢索系統")
PAGE = Path(__file__).parent / "static" / "index.html"


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    history: list[str] = Field(default_factory=list, max_length=10)


class Meta(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    version: str | None = Field(default=None, max_length=20)
    effective_date: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    announce_date: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    status: str | None = Field(default=None, pattern=r"^(void|draft)?$")


@app.get("/")
def home():
    return FileResponse(PAGE)


@app.get("/api/info")
def info():
    name = config.KNOWLEDGE_BASES.get(config.KB, (config.KB,))[0]
    return {"kb": config.KB, "name": name, "model": config.LLM_MODEL}


@app.post("/api/documents")
def upload(files: list[UploadFile] = File(...)):
    results = []
    for file in files:
        name = Path((file.filename or "未命名").replace("\\", "/")).name
        try:
            data = file.file.read(config.MAX_FILE_MB * 1024 * 1024 + 1)
            results.append(ingest(name, data))
        except (ParseError, llm.LLMError) as exc:
            results.append({"status": "error", "filename": name, "message": str(exc)})
        except Exception:  # 一個檔案出錯不能影響其他檔
            logging.exception("匯入失敗：%s", name)
            results.append({"status": "error", "filename": name, "message": "處理時發生錯誤，已略過這個檔案。"})
    return results


@app.get("/api/documents")
def documents():
    index = Index.current()
    state, docs = index.state, index.docs
    out = []
    for doc_id, doc in docs.items():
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
        out.append(doc | {"tags": sorted(set(tags))})
    return out


@app.patch("/api/documents/{doc_id}")
def edit(doc_id: int, meta: Meta):
    store.update_meta(doc_id, meta.model_dump(exclude_none=True))
    return {"ok": True}


@app.delete("/api/documents/{doc_id}")
def remove(doc_id: int):
    store.delete_document(doc_id)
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
