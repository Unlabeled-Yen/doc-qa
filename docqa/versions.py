"""步驟五：判斷哪些內容現在有效。

兩種「改版」：
1. 同一份規範出新版：標題去掉版本字樣後相同，用日期、版本號排序。
2. 規範本身沒改版，另一份公告改了其中一條（公告又可能被撤回或更正）：
   靠公告裡的關係用語（修正、撤回、更正）加上被提到的標題或文號來連。
全部用程式判斷，結果可以解釋、可以重現。
"""

import difflib
import re
import unicodedata
from datetime import date

from .chunk import split_sentences
from .meta import title_key
from .textnorm import chinese_to_int

REVOKE = re.compile(r"撤回|撤銷|廢止|停止適用|作廢")
CORRECT = re.compile(r"更正|勘誤")
AMEND = re.compile(r"修正|修訂|修改|調整|變更|增訂|改為|改由|改以|取代")


def _order_key(docs: list[dict]):
    """找出全部版本都有的依據：生效日 > 版本號 > 公告日。"""
    for field in ("effective_date", "version", "announce_date"):
        if not all(d[field] for d in docs):
            continue
        if field == "version":
            key = lambda d: tuple(int(n) for n in re.findall(r"\d+", d["version"]))  # noqa: E731
        else:
            key = lambda d, f=field: d[f]  # noqa: E731
        if len({key(d) for d in docs}) == len(docs):
            return key
    return None


NOTICE = re.compile(r"公告|通知|通告|函|更正|勘誤|撤回|撤銷|廢止|修正|修訂|調整|變更")
INFORMAL = re.compile(r"往來信件|會議紀錄|週會紀錄|月會紀錄|專案進度|需求討論|常見問題|問答|FAQ", re.I)
INFORMAL_BODY = re.compile(r"(?:^|\n)(?:category\s*:\s*(?:emails|meetings|projects|faq)|[-*]\s*寄件人\s*[：:])", re.I)
TENTATIVE = re.compile(r"草案|提案|建議|討論|擬|研議|考慮")
PAST_REVOKE = re.compile(r"已(?:由|經|遭|被)[^，。；]{0,40}(?:撤回|撤銷|廢止)|已(?:撤回|廢止)之")
REFERENCE_ONLY = re.compile(r"(?:恢復|仍|改|請|均|續|悉)?依\s*(?:現行|本辦法|原)?\s*$")
ANY_VERB = re.compile("|".join(p.pattern for p in (REVOKE, CORRECT, AMEND)))


def _compact(text: str) -> str:
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", text)).lower()


def relations(docs: list[dict], texts: dict[int, str]) -> list[dict]:
    """找出「文件 A 撤回／更正／修正 文件 B」。texts 是每份文件的全文。

    文件很多時不能兩兩逐句比：先跳過沒有關係用語的文件，再用子字串挑出「可能提到」的對象。
    """
    keys = {d["id"]: title_key(d["title"]) for d in docs}
    by_id = {d["id"]: d for d in docs}
    ordered = sorted(docs, key=lambda d: -len(keys[d["id"]]))  # 長標題先比
    found = []
    for source in docs:
        body = source["title"] + "\n" + texts.get(source["id"], "")
        if (
            source.get("status") == "draft"
            or INFORMAL.search(source["title"])
            or INFORMAL_BODY.search(body[:600])
            or not ANY_VERB.search(body)
        ):
            continue
        whole = _compact(body)
        mentioned = [
            t for t in ordered
            if keys[t["id"]] != keys[source["id"]] and len(keys[t["id"]]) >= 4
            and (keys[t["id"]] in whole or (t["doc_no"] and t["doc_no"] in body))
        ]  # fmt: skip
        if not mentioned:
            continue
        is_notice = bool(NOTICE.search(source["title"]))
        groups: dict[str, list[dict]] = {}
        for target in mentioned:
            groups.setdefault(keys[target["id"]], []).append(target)
        hits: dict[int, list[str]] = {}
        for sentence in split_sentences(body):
            compact = _compact(sentence)
            # 「更正〈修正差旅辦法公告〉」指的是那則公告，不是差旅辦法，所以比到就從句子拿掉；
            # 同一個 title_key 的新舊版本要整組先比完再拿掉，否則只比到舊版、新版會被漏掉。
            for key, targets in groups.items():
                matched_key = key in compact
                for target in targets:
                    number = target["doc_no"]
                    if matched_key or (number and number in sentence):
                        hits.setdefault(target["id"], []).append(sentence)
                if matched_key:
                    compact = compact.replace(key, "")
        for target_id, sentences in hits.items():
            target = by_id[target_id]
            key, number = keys[target_id], target["doc_no"]
            # 只有公告類文件，或明確用書名號引用時，才算修改關係；提案與討論不算決議
            firm = [s for s in sentences if not TENTATIVE.search(s.replace(target["title"], ""))
                    and (is_notice or f"《{target['title']}》" in s)]  # fmt: skip
            if not firm:
                continue
            # 逐小句檢查：避免把「A 停止適用，恢復依 B 辦理」誤判成撤回 B，或把「已由 X 撤回」當成新撤回令
            active_clauses = []
            for sent in firm:
                for sub in re.split(r"[，,；;]", sent):
                    if not (key in _compact(sub) or (number and number in sub)):
                        continue
                    if PAST_REVOKE.search(sub):
                        continue
                    pos = sub.find(target["title"])
                    if pos < 0 and number:
                        pos = sub.find(number)
                    before = sub[:pos].rstrip("《「『(（ ") if pos >= 0 else ""
                    if REFERENCE_ONLY.search(before):
                        continue
                    active_clauses.append(sub.replace(target["title"], ""))
            outside = " ".join(active_clauses)
            if REVOKE.search(outside):
                kind = "revoke"
            elif CORRECT.search(outside):
                kind = "correct"
            elif AMEND.search(outside):
                kind = "amend"
            else:
                continue
            source_date = source["effective_date"] or source["announce_date"]
            target_date = target["effective_date"] or target["announce_date"]
            if source_date and target_date and source_date < target_date:
                continue  # 比目標還舊的公告不可能修改它
            numbers = re.findall(r"第\s*([一二三四五六七八九十百零〇\d]+)\s*[條點]", body)
            clauses = sorted({c for n in numbers if (c := chinese_to_int(n))})
            found.append({"source": source["id"], "target": target_id, "kind": kind,
                          "clauses": clauses, "date": source_date})  # fmt: skip
    return found


def resolve(docs: list[dict], texts: dict[int, str], today: str = "") -> dict:
    """整理出現在的狀態。

    回傳：
      superseded  {舊版 id: 現行版 id}
      pending     尚未生效的文件 id
      revoked     {被撤回的 id: 撤回它的 id}
      amendments  [{source, target, clauses, date}]：有效中的修改關係
      unordered   無法判斷新舊的同名文件組
    """
    today = today or date.today().isoformat()
    pending = {d["id"] for d in docs if d["effective_date"] > today}
    all_relations = relations(docs, texts)
    drafts = {d["id"] for d in docs if d.get("status") == "draft"}
    void = {d["id"] for d in docs if d.get("status") == "void"}
    revoked = {r["target"]: r["source"] for r in all_relations if r["kind"] == "revoke" and r["source"] not in pending}

    families: dict[str, list[dict]] = {}
    for doc in docs:
        if doc["id"] not in pending and doc["id"] not in revoked and not doc.get("status"):
            families.setdefault(title_key(doc["title"]) or str(doc["id"]), []).append(doc)
    superseded, unordered = {}, []
    for family in families.values():
        if len(family) < 2:
            continue
        key = _order_key(family)
        if key is None:
            unordered.append([d["id"] for d in family])
            continue
        newest = max(family, key=key)
        superseded |= {d["id"]: newest["id"] for d in family if d is not newest}

    active = [
        r
        for r in all_relations
        if r["kind"] != "revoke"
        and r["source"] not in revoked
        and r["source"] not in pending
        and r["source"] not in void
        and r["target"] not in void
    ]
    amendments = [r for r in active if r["target"] not in superseded]
    # 更正公告的內容要一路套到被更正公告所修改的規範上
    for correction in [r for r in active if r["kind"] == "correct"]:
        for original in [r for r in active if r["source"] == correction["target"]]:
            if original["target"] not in superseded:
                amendments.append(
                    correction
                    | {
                        "target": original["target"],
                        "clauses": correction["clauses"] or original["clauses"],
                        "via": original["source"],
                    }
                )
    amendments.sort(key=lambda r: r["date"])
    return {
        "superseded": superseded,
        "drafts": drafts,
        "void": void,
        "pending": pending,
        "revoked": revoked,
        "amendments": amendments,
        "unordered": unordered,
    }


def inactive_doc_ids(state: dict) -> set[int]:
    """不能當依據的文件：舊版、尚未生效、被撤回、廢止與草案。"""
    return set(state["superseded"]) | state["pending"] | set(state["revoked"]) | state["void"] | state["drafts"]


def diff(old_text: str, new_text: str) -> list[dict]:
    """逐句比較兩段文字，只回傳有變的句子。"""
    old, new = split_sentences(old_text), split_sentences(new_text)
    used: set[int] = set()
    changes = []
    for sentence in new:
        ratios = [(difflib.SequenceMatcher(None, o, sentence).ratio(), i) for i, o in enumerate(old) if i not in used]
        ratio, index = max(ratios, default=(0, -1))
        if ratio >= 0.5:
            used.add(index)
            if _plain(old[index]) != _plain(sentence):
                changes.append({"old": old[index], "new": sentence})
        else:
            changes.append({"old": "", "new": sentence})
    changes += [{"old": o, "new": ""} for i, o in enumerate(old) if i not in used]
    return changes


def _plain(text: str) -> str:
    return re.sub(r"[\s\W_]", "", unicodedata.normalize("NFKC", text))
