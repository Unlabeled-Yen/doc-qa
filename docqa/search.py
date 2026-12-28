"""步驟四：混合檢索。向量找「意思相近」，BM25 找「字面相同」，再用 RRF 合併。

為什麼兩種都要：向量懂換句話說（特休＝特別休假），但對料號、條號、金額不敏感；
BM25 剛好相反。RRF 只看名次不看分數，兩種分數單位不同也能合併。
"""

import math
import re
import unicodedata
from collections import Counter, defaultdict

import numpy as np

from . import config


def tokenize(text: str) -> list[str]:
    """英數字串整串當一個詞（料號、版本號）；中文取相鄰兩字（bigram），不需要詞庫。"""
    text = unicodedata.normalize("NFKC", text).lower()
    tokens = re.findall(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*", text)
    for run in re.findall(r"[\u3400-\u9fff]+", text):
        tokens += [run[i : i + 2] for i in range(len(run) - 1)] or [run]
    return tokens


class BM25:
    """標準 BM25：詞越稀有權重越高；同詞出現多次效果遞減；長段落打折。

    建一次、查很多次：切詞只在文件有變動時做，提問時只算查詢詞出現過的段落。
    """

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.size = k1, len(documents)
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        lengths = []
        for i, document in enumerate(documents):
            counts = Counter(tokenize(document))
            lengths.append(sum(counts.values()))
            for term, frequency in counts.items():
                self.postings[term].append((i, frequency))
        average = sum(lengths) / len(lengths) if lengths else 1
        self.norms = [k1 * (1 - b + b * n / (average or 1)) for n in lengths]

    def scores(self, query: str) -> np.ndarray:
        scores = np.zeros(self.size)
        for term in set(tokenize(query)):
            posting = self.postings.get(term, [])
            if not posting:
                continue
            idf = math.log(1 + (self.size - len(posting) + 0.5) / (len(posting) + 0.5))
            for i, frequency in posting:
                scores[i] += idf * frequency * (self.k1 + 1) / (frequency + self.norms[i])
        return scores


def hybrid(query_vector: np.ndarray, keyword: np.ndarray, vectors: np.ndarray, top_k: int = 0) -> list[dict]:
    """回傳前 k 名，附上各自的向量名次、BM25 名次，介面要顯示。"""
    if not len(keyword):
        return []
    cosine = vectors @ query_vector
    vector_rank = {int(i): r for r, i in enumerate(np.argsort(-cosine), start=1)}
    keyword_rank = {int(i): r for r, i in enumerate(np.argsort(-keyword), start=1) if keyword[i] > 0}
    results = []
    for i in range(len(keyword)):
        score = 1 / (config.RRF_K + vector_rank[i])
        if i in keyword_rank:
            score += 1 / (config.RRF_K + keyword_rank[i])
        results.append(
            {
                "index": i,
                "rrf": score,
                "vector_rank": vector_rank[i],
                "vector_score": float(cosine[i]),
                "bm25_rank": keyword_rank.get(i),
                "bm25_score": float(keyword[i]),
            }
        )
    results.sort(key=lambda r: (-r["rrf"], r["vector_rank"]))
    k = top_k or config.TOP_K
    chosen = results[:k]
    missed = [r for r in results[k:] if r["vector_rank"] <= config.VECTOR_KEEP]
    if missed:
        chosen = chosen[: k - len(missed)] + missed
    return chosen


IDENTIFIER = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+(?![A-Za-z0-9])")


def second_hop_query(question: str, texts: list[str]) -> str:
    """問題裡有料號、文號這類編號時：把第一輪找到、提到該編號的那幾行併入問題再查一次。

    例如先查到「某料號屬於三級」，第二輪才找得到「三級的時限」。
    """
    codes = [c.lower() for c in IDENTIFIER.findall(question) if len(c) >= 5]
    lines = [line for t in texts for line in t.split("\n") if any(c in line.lower() for c in codes)]
    if not lines:
        return ""
    return IDENTIFIER.sub(" ", question + " " + " ".join(dict.fromkeys(lines))[:300])


def sub_questions(question: str) -> list[str]:
    """一句話問兩件事時拆開檢索，避免其中一件佔掉所有名額。"""
    parts = [p.strip() for p in re.split(r"[？?；;]|另外|還有", question)]
    parts = [p for p in parts if len(p) >= 6]
    return parts if len(parts) > 1 else []


def merge(rankings: list[list[dict]], top_k: int) -> list[dict]:
    """輪流從每一份排名各取一名，直到取滿。"""
    chosen: dict[int, dict] = {}
    for position in range(max((len(r) for r in rankings), default=0)):
        for ranking in rankings:
            if position < len(ranking) and len(chosen) < top_k:
                chosen.setdefault(ranking[position]["index"], ranking[position])
    return list(chosen.values())
