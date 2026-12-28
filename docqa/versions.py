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


def relations(docs: list[dict], texts: dict[int, str]) -> list[dict]:
    """找出「文件 A 撤回／更正／修正 文件 B」。texts 是每份文件的全文。"""
    keys = {d["id"]: title_key(d["title"]) for d in docs}
    found = []
    for source in docs:
        sentences = split_sentences(source["title"] + "\n" + texts.get(source["id"], ""))
        hits: dict[int, list[str]] = {}
        for sentence in sentences:
            compact = re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", sentence)).lower()
            # 先比長標題：「更正〈修正差旅辦法公告〉」指的是那則公告，不是差旅辦法
            for target in sorted(docs, key=lambda d: -len(keys[d["id"]])):
                key = keys[target["id"]]
                if target["id"] == source["id"] or key == keys[source["id"]] or len(key) < 4:
                    continue
                number = target["doc_no"]
                by_number = bool(number) and number in sentence
                if key in compact or by_number:
                    compact = compact.replace(key, "")
                    hits.setdefault(target["id"], []).append(sentence)
        for target_id, mentions in hits.items():
            target = next(d for d in docs if d["id"] == target_id)
            joined = " ".join(mentions)
            # 標題本身的關係用語（例如「修正〇〇辦法」）不能算進被提到文件的名稱裡
            outside = joined.replace(target["title"], "")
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
            clauses = {
                chinese_to_int(n)
                for n in re.findall(
                    r"第\s*([一二三四五六七八九十百零〇\d]+)\s*條", texts.get(source["id"], "") + source["title"]
                )
            }
            found.append(
                {
                    "source": source["id"],
                    "target": target_id,
                    "kind": kind,
                    "clauses": sorted(c for c in clauses if c),
                    "date": source_date,
                }
            )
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
    revoked = {r["target"]: r["source"] for r in all_relations if r["kind"] == "revoke" and r["source"] not in pending}

    families: dict[str, list[dict]] = {}
    for doc in docs:
        if doc["id"] not in pending and doc["id"] not in revoked:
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
        r for r in all_relations if r["kind"] != "revoke" and r["source"] not in revoked and r["source"] not in pending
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
        "pending": pending,
        "revoked": revoked,
        "amendments": amendments,
        "unordered": unordered,
    }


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
