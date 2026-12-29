"""雙層 Hybrid 上層引擎：架構分流（RAG + LLM Wiki／ERP 統計摘要頁）＋ Delta Override 時間戳裁決。

設計原則：
1. 底層 RAG（Vector + BM25）負責撈一手原始切片與最新動態公告；
2. 上層 Wiki（主題彙整頁＋程式算好的 ERP 統計摘要頁）負責跨多份文件的完整制度與統計加總；
3. Delta Override：若 SQLite 內存在生效日／公告日晚於 Wiki 整理基準日（compiled_date）的一手正式文件，
   自動略過受影響的舊 Wiki 段落並以最新一手原件為準，確保現場臨時匯入新公告秒級生效、絕不新舊打架。
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from . import config, llm, profile, search
from .meta import title_key
from .versions import inactive_doc_ids

if TYPE_CHECKING:
    from .pipeline import Index


@dataclass
class WikiPage:
    doc_id: int  # 使用負整數（-1001, -1002...）與 SQLite 原件正整數 id 區隔
    filename: str
    path: Path
    title: str
    wiki_type: str  # "topic" | "erp_summary"
    compiled_date: str
    sources: list[str]
    raw_body: str


@dataclass
class WikiSection:
    page_id: int
    seq: int
    heading: str
    text: str


def route(question: str) -> tuple[str, str]:
    """決定雙層 Hybrid 路線：'erp_wiki' | 'rag_only' | 'hybrid_both'。

    分流規則屬於知識庫設定（samples/profiles/<kb>.json 的 wiki_routing），程式只負責套用；
    沒有設定時一律兩層併查。
    """
    rules = profile.current().get("wiki_routing", {})
    for pat in rules.get("stats_first", []):
        if re.search(pat, question, re.I):
            return "erp_wiki", f"架構分流：ERP／統計彙整優先（命中規則 `{pat}`）＋原件混合檢索"
    for pat in rules.get("primary_only", []):
        if re.search(pat, question, re.I):
            return "rag_only", f"架構分流：純一手原件混合檢索（命中單點規格／通報規則 `{pat}`）"
    return "hybrid_both", "架構分流：雙層併查（LLM Wiki 主題彙整頁 ＋ Vector/BM25 一手原件檢索）"


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    meta: dict[str, str] = {}
    body = raw
    if raw.startswith("---\n"):
        end = raw.find("\n---\n", 4)
        if end != -1:
            for line in raw[4:end].splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = raw[end + 5 :]
    return meta, body.strip()


def _split_sections(body: str, max_chars: int = 1150) -> list[tuple[str, str]]:
    """依 Markdown ## 標題切分 Wiki 頁，過長段落再按行分段並保留標題脈絡。"""
    sections: list[tuple[str, list[str]]] = []
    current_heading = "總覽"
    current_lines: list[str] = []

    for line in body.splitlines():
        if line.startswith("# ") and not current_lines:
            continue
        if line.startswith("## "):
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        sections.append((current_heading, current_lines))

    out: list[tuple[str, str]] = []
    for heading, lines in sections:
        text = "\n".join(lines).strip()
        if not text:
            continue
        if len(text) <= max_chars:
            out.append((heading, text))
            continue
        buf: list[str] = []
        size = 0
        for ln in lines:
            if buf and size + len(ln) + 1 > max_chars:
                chunk_txt = "\n".join(buf).strip()
                if chunk_txt:
                    out.append((heading, chunk_txt))
                buf = [ln]
                size = len(ln)
            else:
                buf.append(ln)
                size += len(ln) + 1
        if buf:
            chunk_txt = "\n".join(buf).strip()
            if chunk_txt:
                out.append((heading, chunk_txt))
    return out


class WikiIndex:
    """管理上層 Wiki 與 ERP 統計摘要頁的混合檢索索引（向量快取在資料庫同一個資料夾）。"""

    _cache: "tuple[tuple[str, str, str], WikiIndex] | None" = None

    @classmethod
    def reset_cache(cls) -> None:
        cls._cache = None

    @classmethod
    def current(cls) -> "WikiIndex | None":
        wiki_dir = config.WIKI_DIRS.get(config.KB)
        if not wiki_dir or not (wiki_dir / "pages").is_dir():
            return None
        files = sorted((wiki_dir / "pages").glob("*.md"))
        if not files:
            return None
        fingerprint = hashlib.sha256(
            b"".join(p.name.encode() + str(p.stat().st_mtime_ns).encode() for p in files)
        ).hexdigest()[:16]
        key = (str(wiki_dir), fingerprint, str(config.DB_PATH))
        if cls._cache is None or cls._cache[0] != key:
            cls._cache = (key, cls(wiki_dir, files, fingerprint))
        return cls._cache[1]

    def __init__(self, wiki_dir: Path, files: list[Path], fingerprint: str):
        self.wiki_dir = wiki_dir
        self.pages: dict[int, WikiPage] = {}
        self.sections: list[WikiSection] = []

        for idx, path in enumerate(files, start=1):
            doc_id = -(1000 + idx)
            raw = path.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            title = meta.get("title") or path.stem
            wtype = meta.get("wiki_type") or "topic"
            # 沒寫整理基準日就視為最舊：任何一手文件都比它新，Delta Override 一律以原件為準
            cdate = meta.get("compiled_date") or "0000-00-00"
            raw_sources = meta.get("sources", "").strip("[]")
            sources = [s.strip() for s in raw_sources.split(",") if s.strip()]
            self.pages[doc_id] = WikiPage(
                doc_id=doc_id,
                filename=path.name,
                path=path,
                title=title,
                wiki_type=wtype,
                compiled_date=cdate,
                sources=sources,
                raw_body=body,
            )
            for seq, (heading, text) in enumerate(_split_sections(body)):
                self.sections.append(WikiSection(page_id=doc_id, seq=seq, heading=heading, text=text))

        index_texts = [f"{self.pages[s.page_id].title}\n{s.heading}\n{s.text}" for s in self.sections]
        self.bm25 = search.BM25(index_texts)

        # 向量快取跟資料庫放在同一個資料夾，換模型或換頁面內容都會換檔名
        model_tag = re.sub(r"[^A-Za-z0-9_.-]", "_", config.EMBED_MODEL)
        cache_path = config.DB_PATH.parent / f"{config.KB}_wiki_{fingerprint}_{model_tag}.npy"
        if cache_path.is_file():
            loaded = np.load(cache_path)
            if loaded.shape[0] == len(index_texts):
                self.vectors = loaded
                return
        self.vectors = llm.embed(index_texts)
        if len(index_texts):
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                np.save(cache_path, self.vectors)
            except OSError:
                pass

    def context(self, section: WikiSection) -> str:
        page = self.pages[section.page_id]
        kind = "ERP 統計摘要頁" if page.wiki_type == "erp_summary" else "Wiki 主題彙整頁"
        parts = [f"《{page.title}》（{kind}）", f"整理基準日 {page.compiled_date}"]
        if page.sources:
            parts.append("依據 " + "、".join(page.sources[:4]))
        if section.heading:
            parts.append(section.heading)
        return "｜".join(parts)


def _overridden_by_newer_primary(page: WikiPage, primary_index: "Index") -> list[dict]:
    """檢查是否有生效日／公告日晚於 Wiki compiled_date 的有效一手文件修改了本頁依據。"""
    state = primary_index.state
    excluded = inactive_doc_ids(state)
    page_codes = {s.upper() for s in page.sources}
    page_keys = {title_key(s) for s in page.sources if len(title_key(s)) >= 3}

    # 找出本頁對應的一手基礎文件 id
    backing_ids: set[int] = set()
    for doc_id, doc in primary_index.docs.items():
        if doc_id in excluded:
            continue
        code = (doc.get("doc_no") or "").upper()
        tkey = title_key(doc.get("title") or "")
        if (code and code in page_codes) or (tkey and tkey in page_keys) or doc["filename"] in page.sources:
            backing_ids.add(doc_id)

    newer_docs: dict[int, dict] = {}
    # 情況 1：有效修改公告的日期晚於 Wiki 整理基準日，且目標文件屬於本頁依據
    for amend in state["amendments"]:
        src_doc = primary_index.docs[amend["source"]]
        src_date = amend.get("date") or src_doc.get("effective_date") or src_doc.get("announce_date") or ""
        if src_date > page.compiled_date and (amend["target"] in backing_ids or amend["source"] in backing_ids):
            newer_docs[src_doc["id"]] = src_doc

    # 情況 2：本頁直接列出的依據文件本身出現了晚於 compiled_date 的新版本
    for doc_id in backing_ids:
        doc = primary_index.docs[doc_id]
        doc_date = doc.get("effective_date") or doc.get("announce_date") or ""
        if doc_date > page.compiled_date:
            newer_docs[doc_id] = doc

    return list(newer_docs.values())


def retrieve_wiki(
    question: str,
    query_vector: np.ndarray,
    mode: str,
    primary_index: "Index",
    *,
    queries: list[str] | None = None,
    query_vectors: np.ndarray | None = None,
) -> tuple[list[dict], list[str], set[int]]:
    """執行上層 Wiki 混合檢索並套用 Delta Override。

    當 queries 含多子問句時（例如複合兩問句同時問庫存與客訴統計），對各子問句分別檢索並交錯合併，
    避免前半問佔滿所有 Wiki 名額。回傳：(wiki_passages, override_rules, backing_primary_doc_ids)。
    """
    windex = WikiIndex.current()
    if windex is None or mode == "rag_only" or not windex.sections:
        return [], [], set()

    def _rank_one(q: str, qv: np.ndarray) -> list[dict]:
        ranked = search.hybrid(qv, windex.bm25.scores(q), windex.vectors, top_k=6)
        if mode == "erp_wiki":
            ranked.sort(
                key=lambda h: (
                    0 if windex.pages[windex.sections[h["index"]].page_id].wiki_type == "erp_summary" else 1,
                    -h["rrf"],
                )
            )
        return ranked

    sub_qs = queries[1:] if queries and len(queries) > 1 else []
    if sub_qs and query_vectors is not None and len(query_vectors) >= len(queries):
        sub_rankings = [_rank_one(sq, sv) for sq, sv in zip(sub_qs, query_vectors[1:], strict=True)]
        hits = search.merge(sub_rankings, top_k=6)
    else:
        hits = _rank_one(question, query_vector)
    if not hits:
        return [], [], set()

    max_take = (4 if len(sub_qs) > 1 else 3) if mode == "erp_wiki" else (3 if len(sub_qs) > 1 else 2)
    min_score = config.MIN_VECTOR_SCORE if mode == "erp_wiki" else config.MIN_VECTOR_SCORE + 0.04

    selected: list[dict] = []
    override_rules: list[str] = []
    backing_doc_ids: set[int] = set()
    overridden_pages: dict[int, list[dict]] = {}

    for hit in hits:
        if len(selected) >= max_take:
            break
        if hit["vector_score"] < min_score and not (mode == "erp_wiki" and hit["bm25_rank"] == 1):
            continue
        sec = windex.sections[hit["index"]]
        page = windex.pages[sec.page_id]

        if page.doc_id not in overridden_pages:
            overridden_pages[page.doc_id] = _overridden_by_newer_primary(page, primary_index)
        newer = overridden_pages[page.doc_id]
        if newer:
            names = "、".join(f"《{d['title']}》（{d['effective_date'] or d['announce_date']}）" for d in newer)
            msg = (
                f"Delta Override：Wiki《{page.title}》（基準日 {page.compiled_date}）"
                f"偵測到更新的一手文件 {names}，自動略過舊 Wiki 摘要並以最新一手原件為準"
            )
            if msg not in override_rules:
                override_rules.append(msg)
            # 把較新的一手文件與其修改對象加入 backing_doc_ids，確保主軌納入對照
            for d in newer:
                backing_doc_ids.add(d["id"])
            continue

        # 收集此 Wiki 頁對應的一手有效文件 id（供版本差異橋接）
        page_codes = {s.upper() for s in page.sources}
        for doc_id, doc in primary_index.docs.items():
            if (doc.get("doc_no") or "").upper() in page_codes:
                backing_doc_ids.add(doc_id)

        rank = {k: hit[k] for k in ("rrf", "vector_rank", "vector_score", "bm25_rank", "bm25_score")}
        kind_note = (
            f"雙層 Hybrid：ERP 程式統計摘要（基準日 {page.compiled_date}）"
            if page.wiki_type == "erp_summary"
            else f"雙層 Hybrid：Wiki 跨文件彙整（基準日 {page.compiled_date}，依據 {', '.join(page.sources[:4])}）"
        )
        selected.append(
            {
                "n": 0,  # 由 pipeline 統一編號
                "index": -(hit["index"] + 1),
                "doc_id": page.doc_id,
                "filename": page.filename,
                "title": page.title,
                "date": page.compiled_date,
                "heading": sec.heading,
                "page": None,
                "page_end": None,
                "text": sec.text,
                "context": windex.context(sec),
                "role": "wiki",
                "wiki_type": page.wiki_type,
                "backing_sources": page.sources,
                "rank": rank,
                "note": kind_note,
            }
        )

    return selected, override_rules, backing_doc_ids


def list_wiki_documents() -> list[dict]:
    """供 API 列出目前知識庫的 Wiki 與 ERP 摘要頁。"""
    windex = WikiIndex.current()
    if windex is None:
        return []
    out = []
    for doc_id, page in sorted(windex.pages.items(), key=lambda x: -x[0]):
        chunks = [s for s in windex.sections if s.page_id == doc_id]
        tag_type = "ERP 統計摘要頁" if page.wiki_type == "erp_summary" else "Wiki 主題彙整頁"
        out.append(
            {
                "id": doc_id,
                "filename": page.filename,
                "title": page.title,
                "version": "Wiki",
                "effective_date": page.compiled_date,
                "announce_date": page.compiled_date,
                "doc_no": "WIKI",
                "status": "",
                "notes": [],
                "chunk_count": len(chunks),
                "tags": [tag_type, *(f"依據 {s}" for s in page.sources[:4])],
                "category": "wiki",
                "has_date": True,
                "family_key": f"wiki:{page.filename}",
                "has_raw_file": True,
                "relations": [],
            }
        )
    return out


def get_wiki_document(doc_id: int) -> dict | None:
    """依負數 doc_id 取得單篇 Wiki 頁完整切片與原始路徑（供右欄全文檢視器閱讀）。"""
    windex = WikiIndex.current()
    if windex is None or doc_id not in windex.pages:
        return None
    page = windex.pages[doc_id]
    meta_list = [d for d in list_wiki_documents() if d["id"] == doc_id]
    if not meta_list:
        return None
    chunks = [
        {
            "id": -(abs(doc_id) * 100 + s.seq),
            "seq": s.seq,
            "heading": s.heading,
            "clause": None,
            "page": None,
            "page_end": None,
            "text": s.text,
        }
        for s in windex.sections
        if s.page_id == doc_id
    ]
    return meta_list[0] | {"chunks": chunks, "_path": page.path}
