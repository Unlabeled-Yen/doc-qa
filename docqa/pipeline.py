"""一次提問的完整流程。想看系統怎麼運作，從這個檔的 ask() 讀起。

改寫追問 → 判斷現行版本 → 混合檢索 → 拒答門檻 → 補上修改公告
→ 找矛盾 → 生成回答 → 檢查引用 → 附上版本差異
"""

import time
from collections.abc import Iterator
from datetime import date

import numpy as np

from . import answer, calculator, config, conflict, llm, present, rerank, search, store, verify, wiki
from .chunk import split_sentences
from .ingest import index_text
from .textnorm import facts
from .versions import INFORMAL, diff, inactive_doc_ids, resolve

STATUS_LABEL = {"grounded": "有依據", "version": "版本差異", "conflict": "內容矛盾", "insufficient": "資料不足"}

# 分流模式下底層原件保留的段落數（其餘空間留給上層 Wiki 彙整頁）
ERP_PRIMARY_TOP_K = 5
HYBRID_PRIMARY_TOP_K = 7
# 題目含明確文號或料號時的原件保底召回上限
MIN_PIN_CODE_LEN = 5
MAX_PINNED_DOCS = 2
MAX_PINNED_CHUNKS = 2
RANK_KEYS = ("rrf", "vector_rank", "vector_score", "bm25_rank", "bm25_score", "rerank_score", "rerank_rank")

# 判斷依據，畫面和「查詢過程」會照這裡的文字說明
RULES = {
    "void": "撤回或廢止的文件不能當結論",
    "amend": "後發的公告優先於較早的規範；規範標示現行不代表沒有被改過",
    "correct": "更正後的說法優先",
    "version": "同一份規範以生效日（或版本號）較新者為現行",
    "draft": "提案、草案不等於決議",
    "unordered": "分不出新舊時兩邊並列，不替使用者選",
}


class Index:
    """把資料庫內容整理成問答需要的樣子。建一次後重複使用，文件有變動才重建。"""

    _cache: tuple | None = None

    @classmethod
    def current(cls) -> "Index":
        key = (str(config.DB_PATH), store.revision(), date.today())
        if cls._cache is None or cls._cache[0] != key:
            cls._cache = (key, cls())
        return cls._cache[1]

    def __init__(self):
        self.docs = {d["id"]: d for d in store.list_documents()}
        self.chunks, self.vectors = store.load_chunks()
        self.by_doc: dict[int, list[int]] = {}
        texts: dict[int, list[str]] = {}
        for i, c in enumerate(self.chunks):
            self.by_doc.setdefault(c["doc_id"], []).append(i)
            texts.setdefault(c["doc_id"], []).append(f"{c['heading']}\n{c['text']}")
        self.state = resolve(list(self.docs.values()), {k: "\n".join(v) for k, v in texts.items()})
        # 現在有效的段落：排除舊版、尚未生效、撤回、廢止和草案
        excluded = inactive_doc_ids(self.state)
        self.active_ids = [i for i, c in enumerate(self.chunks) if c["doc_id"] not in excluded]
        self.bm25 = search.BM25(
            [
                index_text(self.docs[c["doc_id"]]["title"], c["heading"], c["text"])
                for c in (self.chunks[i] for i in self.active_ids)
            ]
        )

    def context(self, chunk: dict) -> str:
        """每段的出處與日期，模型和使用者都看得到。"""
        doc = self.docs[chunk["doc_id"]]
        parts = [f"《{doc['title']}》"]
        if doc["version"]:
            parts.append(f"版本 {doc['version']}")
        if doc["effective_date"]:
            parts.append(f"生效日 {doc['effective_date']}")
        elif doc["announce_date"]:
            parts.append(f"公告日 {doc['announce_date']}")
        if chunk["heading"]:
            parts.append(chunk["heading"])
        return "｜".join(parts)

    def chunks_of(self, doc_id: int) -> list[int]:
        return self.by_doc.get(doc_id, [])

    def closest(self, doc_id: int, to: int) -> int | None:
        """在另一份文件找對應段落：先看條號，再看向量相似度。"""
        candidates = self.chunks_of(doc_id)
        clause = self.chunks[to]["clause"]
        same = [i for i in candidates if clause is not None and self.chunks[i]["clause"] == clause]
        candidates = same or candidates
        if not candidates:
            return None
        return max(candidates, key=lambda i: float(self.vectors[i] @ self.vectors[to]))

    def source(self, i: int, n: int, role: str, rank: dict | None = None) -> dict:
        c = self.chunks[i]
        doc = self.docs[c["doc_id"]]
        return {
            "n": n,
            "index": i,
            "doc_id": c["doc_id"],
            "filename": doc["filename"],
            "title": doc["title"],
            "date": doc["effective_date"] or doc["announce_date"],
            "heading": c["heading"],
            "page": c["page"],
            "page_end": c["page_end"],
            "text": c["text"],
            "context": self.context(c),
            "role": role,
            "rank": rank,
            "note": "",
        }


def _include(index: Index, passages: list[dict], i: int, role: str) -> dict:
    """取得段落 i；還沒在清單裡就加進去。"""
    for passage in passages:
        if passage["index"] == i:
            return passage
    passage = index.source(i, len(passages) + 1, role)
    passages.append(passage)
    return passage


def apply_amendments(index: Index, passages: list[dict]) -> list[dict]:
    """公告改了某條規範時：把公告段落也交給模型、舊句子標記掉，並回傳改了什麼。"""
    changes = []
    for amendment in index.state["amendments"]:
        source_doc, target_doc = index.docs[amendment["source"]], index.docs[amendment["target"]]
        source_ids = index.chunks_of(source_doc["id"])
        target_ids = index.chunks_of(target_doc["id"])
        clauses = set(amendment["clauses"])
        if clauses:
            target_ids = [i for i in target_ids if index.chunks[i]["clause"] in clauses] or target_ids
        present_ids = {p["index"] for p in passages}
        if not present_ids & (set(target_ids) | set(source_ids)):
            continue

        # 把公告裡含數值的句子，和原文最相似的句子配成對
        new = [(i, s) for i in source_ids for s in split_sentences(index.chunks[i]["text"]) if facts(s)]
        old = [(i, s) for i in target_ids for s in split_sentences(index.chunks[i]["text"]) if facts(s)]
        pairs = []
        if new and old:
            matrix = llm.embed([s for _, s in old]) @ llm.embed([s for _, s in new]).T
            for row, (i, before) in enumerate(old):
                best = int(np.argmax(matrix[row]))
                j, after = new[best]
                if matrix[row, best] >= config.PAIR_SIMILARITY and facts(after) - facts(before):
                    pairs.append((i, before, j, after))
        if pairs:
            involved_old = sorted({i for i, *_ in pairs})
            involved_new = sorted({j for _, _, j, _ in pairs})
        elif clauses and target_ids and source_ids:  # 沒有數字可對齊：整條原文對公告
            involved_old = target_ids[:2]
            anchor = index.vectors[target_ids[0]]
            involved_new = [max(source_ids, key=lambda j: float(index.vectors[j] @ anchor))]
        else:
            continue
        if not present_ids & (set(involved_old) | set(involved_new)):
            continue  # 這則公告改的不是這次問到的部分

        label = f"《{source_doc['title']}》（{amendment['date'] or '日期不明'}）"
        old_passages = [_include(index, passages, i, "amendment") for i in involved_old]
        new_passages = [_include(index, passages, j, "amendment") for j in involved_new]
        for passage in old_passages:
            passage["note"] = f"本段部分內容已被{label}修改，衝突處以公告為準"
            for i, before, _, _ in pairs:
                if i == passage["index"]:
                    text = passage.get("model_text", passage["text"])
                    passage["model_text"] = text.replace(before, f"（此句已被{label}修改）")
        for passage in new_passages:
            passage["note"] = f"修改《{target_doc['title']}》的公告，以此為準"
        verb = "更正" if amendment["kind"] == "correct" else "修改"
        changes.append(
            {
                "kind": "amendment",
                "rule": RULES["correct" if amendment["kind"] == "correct" else "amend"],
                "rule_event": f"{verb}公告",
                "title": target_doc["title"],
                "old_label": f"《{target_doc['title']}》原文",
                "new_label": f"{label}{verb}後",
                "old_sources": [p["n"] for p in old_passages],
                "new_sources": [p["n"] for p in new_passages],
                "items": [{"old": before, "new": after} for _, before, _, after in pairs]
                or [{"old": old_passages[0]["text"], "new": new_passages[0]["text"]}],
            }
        )
    return changes


def _uses(item: dict, good: list[dict], passage: dict) -> bool:
    """回答有沒有用到這個改變：講出了新舊不同的數值，或引用的就是改過的那一句。"""
    cited = [s["text"] for s in good if passage["n"] in s["sources"]]
    changed = facts(item["new"]) ^ facts(item["old"])
    return any(facts(t) & changed or present.best_sentence(t, passage["text"]) == item["new"] for t in cited)


def _doc_label(doc: dict) -> str:
    parts = [
        f"版本 {doc['version']}" if doc["version"] else "",
        f"生效日 {doc['effective_date']}" if doc["effective_date"] else "",
    ]
    return "、".join(p for p in parts if p) or doc["filename"]


def version_changes(index: Index, passages: list[dict], good: list[dict]) -> tuple[list[dict], list[str]]:
    """回答用到的句子如果在舊版寫得不一樣，逐句列出哪裡變了。"""
    changes, notes, seen = [], [], set()
    cited = {n for s in good for n in s["sources"]}
    for passage in [p for p in passages if p["n"] in cited]:
        for old_doc, new_doc in index.state["superseded"].items():
            if new_doc != passage["doc_id"]:
                continue
            j = index.closest(old_doc, passage["index"])
            if j is None or (old_doc, j) in seen:
                continue
            seen.add((old_doc, j))
            old, new = index.docs[old_doc], index.docs[new_doc]
            items = [
                item
                for item in diff(index.chunks[j]["text"], passage["text"])
                if not item["new"] or _uses(item, good, passage)
            ]
            if not items:
                notes.append(f"《{old['title']}》有舊版（{old['filename']}），這次回答用到的內容沒有改變。")
                continue
            old_passage = _include(index, passages, j, "old_version")
            changes.append(
                {
                    "kind": "version",
                    "rule": RULES["version"],
                    "title": new["title"],
                    "old_label": f"舊版（{_doc_label(old)}）",
                    "new_label": f"現行版（{_doc_label(new)}）",
                    "old_sources": [old_passage["n"]],
                    "new_sources": [passage["n"]],
                    "items": items,
                }
            )
    return changes, notes


def unordered_conflicts(index: Index, passages: list[dict]) -> list[tuple]:
    """同名但分不出新舊的文件：數值不同就並列。"""
    found = []
    for group in index.state["unordered"]:
        for passage in [p for p in passages if p["doc_id"] in group and p["role"] in ("retrieved", "second_hop")]:
            for other in group:
                if other == passage["doc_id"]:
                    continue
                j = index.closest(other, passage["index"])
                if j is None:
                    continue
                for item in diff(passage["text"], index.chunks[j]["text"]):
                    if item["old"] and item["new"] and facts(item["old"]) != facts(item["new"]):
                        partner = _include(index, passages, j, "conflict")
                        found.append((passage, item["old"], partner, item["new"]))
            if found:
                return found[:2]
    return found


def _format_rerank_trace(meta: dict) -> str:
    """格式化精排階段的透明追蹤摘要字串。"""
    model = str(meta.get("model") or config.RERANK_MODEL)
    short_model = model.split("/")[-1].split(":")[0] or model
    if meta.get("applied"):
        return f"精排（{short_model}）：{meta.get('candidates', 0)} 段 → {meta.get('selected', 0)} 段"
    reason = meta.get("fallback_reason")
    reason_map = {
        "pure_rag": "PURE_RAG 模式，維持 RRF 排序",
        "disabled": "已停用，維持 RRF 排序",
        "model_unavailable": "模型未下載，維持 RRF 排序",
        "scoring_failed": "連線失敗或逾時，維持 RRF 排序",
        "empty_candidates": "無候選段落",
    }
    detail = reason_map.get(reason, "維持 RRF 排序")
    return f"精排略過（{detail}）"


def _trim_for_model(passages: list[dict], max_passages: int = 0, max_chars: int = 0) -> list[dict]:
    """限制送進生成模型的總段落數與總字數，避免修正公告附帶大量原表段落塞爆 KV Cache。

    優先保留順序：wiki / retrieved / 最新修改公告（以此為準） > second_hop > 已被修改的舊條文段落。
    """
    limit_p = max_passages or config.MAX_MODEL_PASSAGES
    limit_c = max_chars or config.MAX_MODEL_CHARS
    if len(passages) <= limit_p and sum(len(p["text"]) for p in passages) <= limit_c:
        return passages

    def priority(p: dict) -> int:
        role = p.get("role", "")
        if role in ("wiki", "retrieved"):
            return 0
        if role == "amendment" and "以此為準" in p.get("note", ""):
            return 0
        if role == "second_hop":
            return 1
        return 2

    ranked = sorted(enumerate(passages), key=lambda pair: (priority(pair[1]), pair[0]))
    chosen_indices: list[int] = []
    used_chars = 0
    for orig_idx, p in ranked:
        if len(chosen_indices) >= limit_p:
            break
        plen = len(p["text"])
        if chosen_indices and used_chars + plen > limit_c:
            continue
        chosen_indices.append(orig_idx)
        used_chars += plen
    chosen_indices.sort()
    return [passages[i] for i in chosen_indices]


def _pin_identifier_passages(
    index: Index,
    standalone: str,
    query_vector: np.ndarray,
    active: list[int],
    primary_passages: list[dict],
) -> None:
    """題目指名特定文號或型號時，保底納入對應正式文件最相關的段落，避免被大量會議或信件討論淹沒。"""
    exact_codes = [c.lower() for c in search.IDENTIFIER.findall(standalone) if len(c) >= MIN_PIN_CODE_LEN]
    if not exact_codes:
        return
    active_set = set(active)
    present_docs = {p["doc_id"] for p in primary_passages}
    present_idx = {p["index"] for p in primary_passages}
    pinned = 0
    for doc_id, doc in index.docs.items():
        if pinned >= MAX_PINNED_DOCS or doc_id in present_docs or INFORMAL.search(doc.get("title", "")):
            continue
        doc_tag = f"{doc.get('doc_no') or ''} {doc.get('filename') or ''} {doc.get('title') or ''}".lower()
        if not any(code in doc_tag for code in exact_codes):
            continue
        doc_chunks = [i for i in index.chunks_of(doc_id) if i in active_set and i not in present_idx]
        if not doc_chunks:
            continue
        doc_chunks.sort(key=lambda i: -float(index.vectors[i] @ query_vector))
        for best_i in doc_chunks[:MAX_PINNED_CHUNKS]:
            vec_s = float(index.vectors[best_i] @ query_vector)
            rank = {"vector_score": vec_s, "vector_rank": 1, "rrf": 0.0}
            primary_passages.insert(0, index.source(best_i, 0, "retrieved", rank))
            present_idx.add(best_i)
        present_docs.add(doc_id)
        pinned += 1


def _retrieve_primary(
    index: Index,
    standalone: str,
    queries: list[str],
    query_vectors: np.ndarray,
    route_mode: str,
    lap,
    trace: dict,
) -> list[dict]:
    """底層一手原件混合檢索（Vector + BM25 + RRF）、獨立精排、精確編號保底與二輪檢索。"""
    active = index.active_ids
    if not active:
        return []
    query_vector = query_vectors[0]
    vectors = index.vectors[active]
    if route_mode == "erp_wiki":
        primary_limit = ERP_PRIMARY_TOP_K
    elif route_mode == "hybrid_both":
        primary_limit = HYBRID_PRIMARY_TOP_K
    else:
        primary_limit = config.TOP_K

    rerank_enabled = bool(config.RERANK_ENABLED) and not config.PURE_RAG
    candidate_limit = (
        max(primary_limit, config.RERANK_CANDIDATES)
        if rerank_enabled and rerank.is_available()
        else primary_limit
    )
    rankings = [
        search.hybrid(v, index.bm25.scores(q), vectors, top_k=candidate_limit)
        for q, v in zip(queries, query_vectors, strict=True)
    ]
    raw_candidates = search.merge(rankings[1:] or rankings, candidate_limit)
    lap("retrieval")

    active_chunks = [index.chunks[i] for i in active]
    ranked, rerank_meta = rerank.rerank(
        standalone,
        raw_candidates,
        active_chunks,
        primary_limit,
        enabled=rerank_enabled,
        sub_queries=queries[1:] or None,
    )
    lap("rerank")
    rerank_summary = _format_rerank_trace(rerank_meta)
    trace["rerank"] = rerank_summary
    trace["checks"].append(rerank_summary)

    primary_passages: list[dict] = []
    for n, hit in enumerate(ranked, start=1):
        rank = {k: hit[k] for k in RANK_KEYS if k in hit}
        primary_passages.append(index.source(active[hit["index"]], n, "retrieved", rank))

    _pin_identifier_passages(index, standalone, query_vector, active, primary_passages)

    follow_up = search.second_hop_query(standalone, [p["text"] for p in primary_passages])
    if follow_up:
        hop = search.hybrid(llm.embed([follow_up])[0], index.bm25.scores(follow_up), vectors)
        found = {p["index"] for p in primary_passages}
        for hit in [h for h in hop if active[h["index"]] not in found][: config.SECOND_HOP]:
            primary_passages.append(index.source(active[hit["index"]], len(primary_passages) + 1, "second_hop"))
        trace["checks"].append("問題含編號：用第一輪找到的內容再檢索一次")
    return primary_passages


def _bridge_wiki_amendments(
    index: Index,
    backing_doc_ids: set[int],
    query_vector: np.ndarray,
    primary_passages: list[dict],
) -> None:
    """命中的 Wiki 頁若關聯到有效修改公告，確保該一手公告段落也進入候選池以保留版本對照。"""
    if not backing_doc_ids or not index.active_ids:
        return
    present_doc_ids = {p["doc_id"] for p in primary_passages}
    for amend in index.state["amendments"]:
        if (amend["source"] in backing_doc_ids or amend["target"] in backing_doc_ids) and (
            amend["source"] not in present_doc_ids
        ):
            src_chunks = index.chunks_of(amend["source"])
            if src_chunks:
                best_c = max(src_chunks, key=lambda idx: float(index.vectors[idx] @ query_vector))
                if float(index.vectors[best_c] @ query_vector) >= config.MIN_VECTOR_SCORE:
                    primary_passages.append(index.source(best_c, 0, "retrieved"))
                    present_doc_ids.add(amend["source"])


def _link_wiki_citations(
    index: Index,
    passages: list[dict],
    good: list[dict],
    changes: list[dict],
    cited: set[int],
) -> None:
    """若句子引用了 Wiki 彙整頁，且其一手依據剛好對應本次找出的修改條文且數值吻合，補上一手公告引用編號。"""
    by_n = {p["n"]: p for p in passages}
    for sentence in good:
        wiki_codes = {
            code.upper()
            for n in sentence["sources"]
            if by_n.get(n, {}).get("role") == "wiki"
            for code in by_n[n].get("backing_sources", [])
        }
        if not wiki_codes:
            continue
        s_facts = facts(sentence["text"])
        for change in changes:
            for new_n in change["new_sources"]:
                p_doc = index.docs.get(by_n[new_n]["doc_id"], {})
                if (p_doc.get("doc_no") or "").upper() in wiki_codes:
                    c_new_facts = set().union(*(facts(it["new"]) for it in change["items"]))
                    if (not s_facts or s_facts & c_new_facts) and new_n not in sentence["sources"]:
                        sentence["sources"].append(new_n)
                        cited.add(new_n)


def _collect_notes(
    index: Index,
    passages: list[dict],
    cited: set[int],
    checked: list[dict],
    good: list[dict],
    base_notes: list[str],
) -> list[str]:
    """彙整撤回提醒、尚未生效新版提醒與引用未過警告。"""
    notes = list(base_notes)
    state = index.state
    cited_titles = {p["title"] for p in passages if p["n"] in cited}
    for old_id, by_id in state["revoked"].items():
        old, by = index.docs[old_id], index.docs[by_id]
        if by["title"] in cited_titles or any(t in old["title"] for t in cited_titles):
            notes.append(f"《{old['title']}》已由《{by['title']}》撤回，不採用其內容。")
    for doc_id in state["pending"]:
        doc = index.docs[doc_id]
        if doc["title"] in cited_titles:
            notes.append(f"另有《{doc['title']}》新版預定 {doc['effective_date']} 生效，目前尚未適用。")
    if len(checked) > len(good):
        notes.append(f"有 {len(checked) - len(good)} 句因找不到來源依據而標示警告，請以原文為準。")
    return list(dict.fromkeys(notes))


def ask(question: str, history: list[str] | None = None) -> Iterator[dict]:
    """逐步產生進度事件，最後一個事件是結果。介面靠進度事件顯示現在做到哪。"""
    timing: dict[str, int] = {}
    tokens = {"input": 0, "output": 0}
    started = last = time.perf_counter()

    def lap(name: str) -> None:
        nonlocal last
        now = time.perf_counter()
        timing[name] = timing.get(name, 0) + round((now - last) * 1000)
        last = now

    def count(used: dict) -> None:
        for key in tokens:
            tokens[key] += used.get(key, 0)

    def stage(name: str, message: str) -> dict:
        return {"type": "progress", "stage": name, "message": message}

    standalone = question
    if history:
        yield stage("search", "理解追問")
        standalone, used = answer.rewrite(question, history)
        count(used)
        lap("rewrite")

    yield stage("search", "找資料")
    index = Index.current()
    state = index.state
    active = index.active_ids
    if config.PURE_RAG:
        route_mode, route_reason = "rag_only", "純 RAG 模式（已停用上層 Wiki 路由）"
    else:
        route_mode, route_reason = wiki.route(standalone)
    trace = {
        "query": standalone,
        "documents": len(index.docs),
        "chunks": len(active),
        "route": route_reason,
        "route_mode": route_mode,
        "sent_to_model": [],
        "checks": [route_reason],
        "rules": [],
    }
    result = {
        "sentences": [],
        "sources": [],
        "changes": [],
        "notes": [],
        "conflicts": [],
        "calculations": [],
        "missing": "",
        "searched": sorted({index.docs[index.chunks[i]["doc_id"]]["title"] for i in active}),
    }
    override_rules: list[str] = []

    def finish(status: str, **fields) -> dict:
        result.update(fields, status=status, label=STATUS_LABEL[status])
        present.add_marks(result)
        result["timeline"] = present.timeline(result["changes"], index.docs, state, result["sources"])
        rules = [*override_rules, *(c["rule"] for c in result["changes"])]
        if result["conflicts"]:
            rules.append(RULES["unordered"])
        for key, ids in (("void", set(state["revoked"]) | state["void"]), ("draft", state["drafts"])):
            if ids:
                names = "、".join(f"《{index.docs[i]['title']}》" for i in sorted(ids)[:5])
                rules.append(f"{RULES[key]}（已排除 {len(ids)} 份：{names}）")
        trace["rules"] = list(dict.fromkeys(rules))
        timing["total"] = round((time.perf_counter() - started) * 1000)
        result.update(timing=timing, tokens=tokens, trace=trace, question=question, standalone_question=standalone)
        store.log_query(standalone, status, timing, tokens)
        return {"type": "result", "result": result}

    if not active and (config.PURE_RAG or wiki.WikiIndex.current() is None):
        yield finish("insufficient", missing="目前沒有任何可查詢的文件，請先匯入。")
        return
    queries = [standalone, *search.sub_questions(standalone)]
    query_vectors = llm.embed(queries)
    query_vector = query_vectors[0]

    # 1. 底層原件檢索 ＋ 2. 上層 Wiki／統計彙整頁分流檢索
    primary_passages = _retrieve_primary(index, standalone, queries, query_vectors, route_mode, lap, trace)
    if config.PURE_RAG:
        wiki_passages, override_rules, backing_doc_ids = [], [], set()
    else:
        wiki_passages, override_rules, backing_doc_ids = wiki.retrieve_wiki(
            standalone,
            query_vector,
            route_mode,
            index,
            queries=queries,
            query_vectors=query_vectors,
        )
    if wiki_passages:
        trace["checks"].append(f"上層 Wiki 命中 {len(wiki_passages)} 段彙整知識頁")
    if override_rules:
        trace["checks"].extend(override_rules)
    _bridge_wiki_amendments(index, backing_doc_ids, query_vector, primary_passages)

    combined = [*wiki_passages, *primary_passages] if route_mode == "erp_wiki" else [*primary_passages, *wiki_passages]
    passages = []
    for n, p in enumerate(combined, start=1):
        p["n"] = n
        passages.append(p)
    result["sources"] = passages
    lap("retrieval")

    if not passages:
        yield finish("insufficient", missing="目前沒有任何可查詢的文件，請先匯入。")
        return
    scored = [p["rank"]["vector_score"] for p in passages if p.get("rank")]
    top_score = max(scored) if scored else 0.0
    result["top_score"] = top_score
    if top_score < config.MIN_VECTOR_SCORE:
        trace["checks"].append(f"最高相似度 {top_score:.3f} 低於門檻 {config.MIN_VECTOR_SCORE}，未呼叫模型")
        yield finish("insufficient", missing="檢索到的段落和問題關聯太低。")
        return
    trace["checks"].append(f"最高相似度 {top_score:.3f}，通過門檻 {config.MIN_VECTOR_SCORE}")

    # 3. 版本修改與矛盾比對
    yield stage("version", "比對版本與矛盾")
    changes = apply_amendments(index, passages)
    lap("versions")
    related = {frozenset((a["source"], a["target"])) for a in state["amendments"]}
    related |= {frozenset((a["source"], a["via"])) for a in state["amendments"] if "via" in a}
    revokers = set(state["revoked"].values()) - {a["source"] for a in state["amendments"]}
    pool = [p for p in passages if p["role"] in ("retrieved", "second_hop") and p["doc_id"] not in revokers]
    conflicts = unordered_conflicts(index, passages)
    confirmed, used = conflict.judge(standalone, conflict.candidates(pool, query_vector, related))
    count(used)
    conflicts += confirmed
    lap("conflict")

    shown = []
    for pa, a, pb, b in conflicts:
        entry = [
            {"source": pa["n"], "context": pa["context"], "text": a},
            {"source": pb["n"], "context": pb["context"], "text": b},
        ]
        if entry not in shown:
            shown.append(entry)
    if shown:
        trace["checks"].append(f"矛盾比對：確認 {len(shown)} 組，直接並列不另生成")
        conflict_sources = {x["source"] for pair in shown for x in pair}
        related_changes = [c for c in changes if conflict_sources & set(c["old_sources"] + c["new_sources"])]
        yield finish("conflict", conflicts=shown, changes=related_changes)
        return

    # 4. 生成回答 ＋ 5. 引用與數值核對 ＋ 6. 確定性算術試算
    yield stage("write", "寫回答")
    for_model = _trim_for_model(
        [p | {"text": p.get("model_text", p["text"])} for p in passages if p["role"] != "old_version"]
    )
    trace["sent_to_model"] = [p["n"] for p in for_model]
    reply, used = answer.generate(standalone, for_model)
    count(used)
    lap("generation")

    yield stage("check", "核對引用與數字")
    checked = verify.check(list(reply.get("sentences", [])), passages, standalone)
    good = verify.usable(checked)
    direct = str(reply.get("direct_answer", "")).strip()
    if direct and answer.is_yes_no(standalone) and good and not any(direct in s["text"] for s in good):
        lead_sources = list(dict.fromkeys(n for s in good for n in s["sources"]))
        lead = verify.check([{"text": direct, "sources": lead_sources}], passages, standalone)
        if verify.usable(lead):
            checked = lead + checked
            good = lead + good
    answerable = bool(reply.get("answerable")) and bool(good)
    trace["checks"].append(f"模型判斷：{'可以回答' if reply.get('answerable') else '資料不足'}")
    trace["checks"].append(f"引用檢查：{len(checked)} 句中有 {len(good)} 句的來源與數值核對得到")
    trace["checks"].append("矛盾比對：確認 0 組")
    lap("verify")

    if not answerable:
        missing = str(reply.get("missing", "")).strip()
        rejected = [v for s in checked for v in s["unsupported"]]
        if rejected:
            missing += " 模型提出的數值在引用段落中找不到：" + "、".join(rejected)
        yield finish("insufficient", missing=missing.strip() or "檢索到的段落沒有直接回答這個問題。")
        return

    cited = {n for s in good for n in s["sources"]}
    _link_wiki_citations(index, passages, good, changes, cited)
    changes = [c for c in changes if cited & set(c["old_sources"] + c["new_sources"])]
    older, base_notes = version_changes(index, passages, good)
    changes += older
    notes = _collect_notes(index, passages, cited, checked, good, base_notes)

    calculations: list[dict] = []
    if not config.PURE_RAG and config.CALCULATOR_ENABLED:
        calculations, calc_used = calculator.compute(standalone, passages, cited_sources=sorted(cited))
        count(calc_used)
        lap("calculator")
        if calculations:
            trace["checks"].append(f"程式試算：完成 {len(calculations)} 項確定性算術計算（Python AST 驗算通過）")
    yield finish(
        "version" if changes else "grounded",
        sentences=checked,
        changes=changes,
        notes=notes,
        calculations=calculations,
    )


def answer_question(question: str, history: list[str] | None = None) -> dict:
    """不需要進度事件時（評測、測試）直接拿結果。"""
    for event in ask(question, history):
        if event["type"] == "result":
            return event["result"]
    raise RuntimeError("流程沒有產生結果")
