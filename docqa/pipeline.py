"""一次提問的完整流程。想看系統怎麼運作，從這個檔的 ask() 讀起。

改寫追問 → 判斷現行版本 → 混合檢索 → 拒答門檻 → 補上修改公告
→ 找矛盾 → 生成回答 → 檢查引用 → 附上版本差異
"""

import time
from collections.abc import Iterator

import numpy as np

from . import answer, config, conflict, llm, search, store, verify
from .chunk import split_sentences
from .ingest import index_text
from .textnorm import facts
from .versions import diff, resolve

STATUS_LABEL = {"grounded": "有依據", "version": "版本差異", "conflict": "內容矛盾", "insufficient": "資料不足"}


class Index:
    """把資料庫內容整理成問答需要的樣子。"""

    def __init__(self):
        self.docs = {d["id"]: d for d in store.list_documents()}
        self.chunks, self.vectors = store.load_chunks()
        texts: dict[int, list[str]] = {}
        for c in self.chunks:
            texts.setdefault(c["doc_id"], []).append(f"{c['heading']}\n{c['text']}")
        self.state = resolve(list(self.docs.values()), {k: "\n".join(v) for k, v in texts.items()})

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

    def active(self) -> list[int]:
        """現在有效的段落：排除舊版、尚未生效、已撤回的文件。"""
        out = set(self.state["superseded"]) | self.state["pending"] | set(self.state["revoked"])
        return [i for i, c in enumerate(self.chunks) if c["doc_id"] not in out]

    def chunks_of(self, doc_id: int) -> list[int]:
        return [i for i, c in enumerate(self.chunks) if c["doc_id"] == doc_id]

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
            "heading": c["heading"],
            "page": c["page"],
            "page_end": c["page_end"],
            "text": c["text"],
            "context": self.context(c),
            "role": role,
            "rank": rank,
            "note": "",
        }


def apply_amendments(index: Index, passages: list[dict]) -> list[dict]:
    """公告改了某條規範時：把公告段落也交給模型，舊句子標記掉，並回傳改了什麼。"""
    changes = []
    for amendment in index.state["amendments"]:
        source_doc, target_doc = index.docs[amendment["source"]], index.docs[amendment["target"]]
        source_ids = index.chunks_of(source_doc["id"])
        target_ids = index.chunks_of(target_doc["id"])
        clauses = set(amendment["clauses"])
        if clauses:
            target_ids = [i for i in target_ids if index.chunks[i]["clause"] in clauses] or target_ids
        present = {p["index"] for p in passages}
        if not present & (set(target_ids) | set(source_ids)):
            continue

        new_sentences = [(i, s) for i in source_ids for s in split_sentences(index.chunks[i]["text"]) if facts(s)]
        old_sentences = [(i, s) for i in target_ids for s in split_sentences(index.chunks[i]["text"])]
        pairs = []
        if new_sentences and old_sentences:
            matrix = llm.embed([s for _, s in old_sentences]) @ llm.embed([s for _, s in new_sentences]).T
            for row, (i, old) in enumerate(old_sentences):
                best = int(np.argmax(matrix[row]))
                j, new = new_sentences[best]
                if matrix[row, best] >= config.PAIR_SIMILARITY and facts(old) and facts(new) - facts(old):
                    pairs.append((i, old, j, new))
        # 沒有數字可對齊時，整條原文對整份公告
        if pairs:
            involved_old = sorted({i for i, *_ in pairs})
            involved_new = sorted({j for _, _, j, _ in pairs})
        elif clauses and target_ids:
            involved_old = target_ids[:2]
            involved_new = [max(source_ids, key=lambda j: float(index.vectors[j] @ index.vectors[target_ids[0]]))]
        else:
            continue
        if not present & (set(involved_old) | set(involved_new)):
            continue  # 這則公告改的不是這次問到的部分

        for i in involved_old + involved_new:
            if i not in {p["index"] for p in passages}:
                passages.append(index.source(i, len(passages) + 1, "amendment"))
        by_index = {p["index"]: p for p in passages}
        label = f"《{source_doc['title']}》（{amendment['date'] or '日期不明'}）"
        for i in involved_old:
            passage = by_index[i]
            passage["note"] = f"本段部分內容已被{label}修改，衝突處以公告為準"
            for old_i, old, _, _ in pairs:
                if old_i == i:
                    passage["model_text"] = passage.get("model_text", passage["text"]).replace(
                        old, f"（此句已被{label}修改）"
                    )
        for j in involved_new:
            by_index[j]["note"] = f"修改《{target_doc['title']}》的公告，以此為準"
        changes.append(
            {
                "kind": "amendment",
                "title": target_doc["title"],
                "old_label": f"《{target_doc['title']}》原文",
                "new_label": f"{label}{'更正' if amendment['kind'] == 'correct' else '修改'}後",
                "old_sources": [by_index[i]["n"] for i in involved_old],
                "new_sources": [by_index[j]["n"] for j in involved_new],
                "items": [{"old": o, "new": n} for _, o, _, n in pairs]
                or [{"old": index.chunks[involved_old[0]]["text"], "new": index.chunks[involved_new[0]]["text"]}],
            }
        )
    return changes


def version_changes(index: Index, passages: list[dict], cited: set[int]) -> tuple[list[dict], list[str]]:
    """被引用的段落如果有舊版，逐句比出哪裡變了。"""
    changes, notes, seen = [], [], set()
    for passage in [p for p in passages if p["n"] in cited]:
        for old_doc, new_doc in index.state["superseded"].items():
            if new_doc != passage["doc_id"]:
                continue
            i = passage["index"]
            j = index.closest(old_doc, i)
            if j is None or (old_doc, j) in seen:
                continue
            seen.add((old_doc, j))
            items = diff(index.chunks[j]["text"], index.chunks[i]["text"])
            old, new = index.docs[old_doc], index.docs[new_doc]
            if not items:
                notes.append(f"《{old['title']}》有舊版（{old['filename']}），這一段內容沒有改變。")
                continue
            old_source = index.source(j, len(passages) + 1, "old_version")
            passages.append(old_source)

            def label(doc):
                parts = [
                    f"版本 {doc['version']}" if doc["version"] else "",
                    f"生效日 {doc['effective_date']}" if doc["effective_date"] else "",
                ]
                return "、".join(p for p in parts if p) or doc["filename"]

            changes.append(
                {
                    "kind": "version",
                    "title": new["title"],
                    "old_label": f"舊版（{label(old)}）",
                    "new_label": f"現行版（{label(new)}）",
                    "old_sources": [old_source["n"]],
                    "new_sources": [passage["n"]],
                    "items": items,
                }
            )
    return changes, notes


def unordered_conflicts(index: Index, passages: list[dict]) -> list[tuple]:
    """同名但分不出新舊的文件：內容有差就並列。"""
    found = []
    for group in index.state["unordered"]:
        for passage in [p for p in passages if p["doc_id"] in group]:
            for other in group:
                if other == passage["doc_id"]:
                    continue
                j = index.closest(other, passage["index"])
                for item in diff(passage["text"], index.chunks[j]["text"]) if j is not None else []:
                    if item["old"] and item["new"] and facts(item["old"]) != facts(item["new"]):
                        partner = next((p for p in passages if p["index"] == j), None)
                        if partner is None:
                            partner = index.source(j, len(passages) + 1, "conflict")
                            passages.append(partner)
                        found.append((passage, item["old"], partner, item["new"]))
            if found:
                return found[:2]
    return found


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

    def finish(result: dict) -> dict:
        timing["total"] = round((time.perf_counter() - started) * 1000)
        result |= {
            "label": STATUS_LABEL[result["status"]],
            "timing": timing,
            "tokens": tokens,
            "question": question,
            "standalone_question": standalone,
        }
        store.log_query(standalone, result["status"], timing, tokens)
        return {"type": "result", "result": result}

    standalone = question
    if history:
        yield {"type": "progress", "message": "理解追問…"}
        standalone, used = answer.rewrite(question, history)
        count(used)
        lap("rewrite")

    yield {"type": "progress", "message": "檢索相關段落…"}
    index = Index()
    active = index.active()
    base = {
        "sentences": [],
        "sources": [],
        "changes": [],
        "notes": [],
        "conflicts": [],
        "missing": "",
        "searched": sorted({index.docs[index.chunks[i]["doc_id"]]["title"] for i in active}),
    }
    if not active:
        yield finish(base | {"status": "insufficient", "missing": "目前沒有任何可查詢的文件，請先匯入。"})
        return
    query_vector = llm.embed([standalone])[0]
    texts = [index_text(index.docs[c["doc_id"]]["title"], c["heading"], c["text"]) for c in index.chunks]
    ranked = search.hybrid(standalone, query_vector, [texts[i] for i in active], index.vectors[active])
    passages = []
    for n, hit in enumerate(ranked, start=1):
        rank = {k: hit[k] for k in ("rrf", "vector_rank", "vector_score", "bm25_rank", "bm25_score")}
        passages.append(index.source(active[hit["index"]], n, "retrieved", rank))
    base["sources"] = passages
    lap("retrieval")

    top_score = max(p["rank"]["vector_score"] for p in passages)
    base["top_score"] = top_score
    if top_score < config.MIN_VECTOR_SCORE:
        yield finish(base | {"status": "insufficient", "missing": "檢索到的段落和問題關聯太低。"})
        return

    changes = apply_amendments(index, passages)
    lap("versions")

    yield {"type": "progress", "message": "比對文件之間是否矛盾…"}
    amendments = index.state["amendments"]
    related = {frozenset((a["source"], a["target"])) for a in amendments}
    related |= {frozenset((a["source"], a["via"])) for a in amendments if "via" in a}
    pool = [p for p in passages if p["role"] == "retrieved"][:5]
    conflicts = unordered_conflicts(index, passages)
    confirmed, used = conflict.judge(conflict.candidates(pool, query_vector, related))
    count(used)
    conflicts += confirmed
    lap("conflict")

    yield {"type": "progress", "message": "本機模型生成回答中（第一次會比較久）…"}
    for_model = [p | {"text": p.get("model_text", p["text"])} for p in passages if p["role"] != "old_version"]
    reply, used = answer.generate(standalone, for_model)
    count(used)
    lap("generation")

    checked = verify.check(reply.get("sentences", []), passages, standalone)
    good = verify.usable(checked)
    answerable = bool(reply.get("answerable")) and bool(good)
    lap("verify")

    shown = []
    for pa, a, pb, b in conflicts:
        entry = [
            {"source": pa["n"], "context": pa["context"], "text": a},
            {"source": pb["n"], "context": pb["context"], "text": b},
        ]
        if entry not in shown:
            shown.append(entry)
    if shown:
        yield finish(base | {"status": "conflict", "conflicts": shown, "changes": changes, "sources": passages})
        return

    if not answerable:
        missing = str(reply.get("missing", "")).strip()
        rejected = [s for s in checked if s["unsupported"]]
        if rejected:
            missing = (
                missing
                + " 模型提出的數值在引用段落中找不到："
                + "、".join(v for s in rejected for v in s["unsupported"])
            ).strip()
        yield finish(
            base
            | {
                "status": "insufficient",
                "sources": passages,
                "missing": missing or "檢索到的段落沒有直接回答這個問題。",
            }
        )
        return

    cited = {n for s in good for n in s["sources"]}
    changes = [c for c in changes if cited & set(c["old_sources"] + c["new_sources"])]
    older, notes = version_changes(index, passages, cited)
    changes += older
    for old_id, by_id in index.state["revoked"].items():
        titles = {p["title"] for p in passages if p["n"] in cited}
        if index.docs[by_id]["title"] in titles or any(t in index.docs[old_id]["title"] for t in titles):
            notes.append(f"《{index.docs[old_id]['title']}》已由《{index.docs[by_id]['title']}》撤回，不採用其內容。")
    for doc_id in index.state["pending"]:
        doc = index.docs[doc_id]
        if any(p["title"] == doc["title"] for p in passages if p["n"] in cited):
            notes.append(f"另有《{doc['title']}》新版預定 {doc['effective_date']} 生效，目前尚未適用。")
    dropped = len(checked) - len(good)
    if dropped:
        notes.append(f"有 {dropped} 句因找不到來源依據而標示警告，請以原文為準。")
    status = "version" if changes else "grounded"
    yield finish(
        base | {"status": status, "sentences": checked, "changes": changes, "notes": notes, "sources": passages}
    )


def answer_question(question: str, history: list[str] | None = None) -> dict:
    """不需要進度事件時（評測、測試）直接拿結果。"""
    for event in ask(question, history):
        if event["type"] == "result":
            return event["result"]
    raise RuntimeError("流程沒有產生結果")
