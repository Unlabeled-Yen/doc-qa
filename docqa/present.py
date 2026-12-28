"""把判斷結果整理成畫面需要的樣子：原文標示、時間軸。

為什麼獨立：這裡只整理顯示，不改變任何判斷，讀邏輯時可以先跳過。
"""

from .chunk import split_sentences
from .search import tokenize


def best_sentence(statement: str, text: str) -> str:
    """原文中和這句話字面重疊最多的那一句，用來標示「引用了哪裡」。"""
    wanted = set(tokenize(statement))
    sentences = split_sentences(text)
    if not sentences or not wanted:
        return ""

    def score(sentence: str) -> float:
        words = set(tokenize(sentence))
        return len(wanted & words) / (len(words) ** 0.5 or 1)

    best = max(sentences, key=score)
    return best if score(best) else ""


def add_marks(result: dict) -> None:
    """每個來源要標黃的句子。"""
    marks: dict[int, set[str]] = {}
    text_of = {s["n"]: s["text"] for s in result["sources"]}
    for sentence in result["sentences"]:
        for n in sentence["sources"]:
            marks.setdefault(n, set()).add(best_sentence(sentence["text"], text_of[n]))
    for pair in result["conflicts"]:
        for side in pair:
            marks.setdefault(side["source"], set()).add(side["text"])
    for change in result["changes"]:
        for side, key in (("old_sources", "old"), ("new_sources", "new")):
            for n in change[side]:
                marks.setdefault(n, set()).update(i[key] for i in change["items"] if i[key] in text_of[n])
    for calc in result.get("calculations", []):
        n = calc.get("source_n")
        quote = calc.get("basis_quote", "")
        if n in text_of and quote:
            marks.setdefault(n, set()).add(quote if quote in text_of[n] else best_sentence(quote, text_of[n]))
    for source in result["sources"]:
        source["marks"] = sorted(m for m in marks.get(source["n"], ()) if m)


def timeline(changes: list[dict], docs: dict, state: dict, sources: list[dict]) -> list[dict]:
    """版本或公告造成差異時，按日期列出每份文件做了什麼、現在算不算數。"""
    doc_of = {s["n"]: s["doc_id"] for s in sources}
    rows: dict[int, dict] = {}

    def add(doc_id: int, event: str, status: str) -> None:
        doc = docs[doc_id]
        rows.setdefault(
            doc_id,
            {
                "date": doc["effective_date"] or doc["announce_date"],
                "title": doc["title"],
                "filename": doc["filename"],
                "event": event,
                "status": status,
            },
        )

    for change in changes:
        amended = change["kind"] == "amendment"
        for n in change["new_sources"]:
            add(doc_of[n], change["rule_event"] if amended else "新版本", "現行")
        for n in change["old_sources"]:
            add(doc_of[n], "原規定" if amended else "舊版本", "部分條文已被修改" if amended else "已被取代")
    involved = list(rows)
    for old_id, by_id in state["revoked"].items():
        if any(docs[a]["title"] in docs[old_id]["title"] for a in involved):
            add(old_id, "曾發布修改公告", "已撤回")
            add(by_id, "撤回公告", "現行")
    return sorted(rows.values(), key=lambda r: r["date"] or "9999")
