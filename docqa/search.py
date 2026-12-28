"""步驟四：混合檢索。向量找「意思相近」，BM25 找「字面相同」，再用 RRF 合併。

為什麼兩種都要：向量懂換句話說（特休＝特別休假），但對料號、條號、金額不敏感；
BM25 剛好相反。RRF 只看名次不看分數，兩種分數單位不同也能合併。
"""

import math
import re
import unicodedata
from collections import Counter

import numpy as np

from . import config


def tokenize(text: str) -> list[str]:
    """英數字串整串當一個詞（料號、版本號）；中文取相鄰兩字（bigram），不需要詞庫。"""
    text = unicodedata.normalize("NFKC", text).lower()
    tokens = re.findall(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*", text)
    for run in re.findall(r"[\u3400-\u9fff]+", text):
        tokens += [run[i : i + 2] for i in range(len(run) - 1)] or [run]
    return tokens


def bm25(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    """標準 BM25：詞越稀有權重越高；同詞出現多次效果遞減；長段落打折。"""
    corpus = [Counter(tokenize(d)) for d in documents]
    lengths = [sum(c.values()) for c in corpus]
    average = sum(lengths) / len(lengths) if lengths else 1
    scores = np.zeros(len(documents))
    for term in set(tokenize(query)):
        containing = sum(1 for c in corpus if term in c)
        if not containing:
            continue
        idf = math.log(1 + (len(corpus) - containing + 0.5) / (containing + 0.5))
        for i, counts in enumerate(corpus):
            frequency = counts.get(term, 0)
            if frequency:
                norm = k1 * (1 - b + b * lengths[i] / average)
                scores[i] += idf * frequency * (k1 + 1) / (frequency + norm)
    return scores


def hybrid(query: str, query_vector: np.ndarray, texts: list[str], vectors: np.ndarray, top_k: int = 0) -> list[dict]:
    """回傳前 k 名，附上各自的向量名次、BM25 名次，介面要顯示。"""
    if not texts:
        return []
    cosine = vectors @ query_vector
    keyword = bm25(query, texts)
    vector_rank = {int(i): r for r, i in enumerate(np.argsort(-cosine), start=1)}
    keyword_rank = {int(i): r for r, i in enumerate(np.argsort(-keyword), start=1) if keyword[i] > 0}
    results = []
    for i in range(len(texts)):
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
    return results[: top_k or config.TOP_K]
