"""步驟四之二：獨立精排模型層（Cross-Encoder Reranker）。

在粗排（Vector + BM25 + RRF）擴大召回之後，以本機 Ollama 精排模型
（預設 dengcao/Qwen3-Reranker-0.6B:Q8_0）針對 (query, passage) 逐段打分並重排，
未安裝模型、連線失敗、超時或停用時 100% 優雅降級回原 RRF 順序。
"""

import json
import logging
import math
import re
import time

import httpx

from . import config, llm

_CACHE_TTL = 60.0
_availability_cache: tuple[tuple[str, str], float, bool] | None = None

_QWEN3_INSTRUCT = "Given a document retrieval query, retrieve relevant passages that answer the query"
_STRUCTURED_SCHEMA = {
    "type": "object",
    "properties": {"score": {"type": "number", "minimum": 0, "maximum": 10}},
    "required": ["score"],
}


def reset_cache() -> None:
    """清除模型可用性快取（供測試或切換設定時使用）。"""
    global _availability_cache
    _availability_cache = None


def is_available() -> bool:
    """檢查本機 Ollama 是否已安裝設定的精排模型（結果快取 60 秒）。"""
    global _availability_cache
    model = config.RERANK_MODEL.strip()
    if not model:
        return False
    cache_key = (config.OLLAMA_URL, model)
    now = time.monotonic()
    if (
        _availability_cache is not None
        and _availability_cache[0] == cache_key
        and (now - _availability_cache[1]) < _CACHE_TTL
    ):
        return _availability_cache[2]

    timeout = min(max(float(config.RERANK_TIMEOUT), 0.5), 5.0)
    models = llm.ollama_model_names(timeout)
    available = models is not None and llm.model_installed(model, models)

    _availability_cache = (cache_key, now, available)
    return available


def _format_qwen3_prompt(query: str, document: str) -> str:
    return (
        "<|im_start|>system\n"
        "Judge whether the Document meets the requirements based on the Query and the Instruct provided. "
        'Note that the answer can only be "yes" or "no".<|im_end|>\n'
        "<|im_start|>user\n"
        f"<Instruct>: {_QWEN3_INSTRUCT}\n"
        f"<Query>: {query}\n"
        f"<Document>: {document}<|im_end|>\n"
        "<|im_start|>assistant\n"
        "<think>\n\n</think>\n\n"
    )


def _logsumexp(values: list[float]) -> float:
    m = max(values)
    return m + math.log(sum(math.exp(v - m) for v in values))


def _score_from_logprobs(data: dict) -> float | None:
    logprobs = data.get("logprobs")
    if not isinstance(logprobs, list) or not logprobs:
        return None
    first = logprobs[0]
    if not isinstance(first, dict):
        return None

    entries = first.get("top_logprobs")
    if not isinstance(entries, list) or not entries:
        entries = [first]

    yes_lps: list[float] = []
    no_lps: list[float] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        tok = str(entry.get("token", "")).strip().lower()
        lp = entry.get("logprob")
        if not isinstance(lp, (int, float)) or isinstance(lp, bool):
            continue
        if tok == "yes":
            yes_lps.append(float(lp))
        elif tok == "no":
            no_lps.append(float(lp))

    if yes_lps and no_lps:
        yes_lp = _logsumexp(yes_lps)
        no_lp = _logsumexp(no_lps)
        m = max(yes_lp, no_lp)
        p_yes = math.exp(yes_lp - m)
        p_no = math.exp(no_lp - m)
        return p_yes / (p_yes + p_no)
    if yes_lps:
        return max(0.0, min(1.0, math.exp(_logsumexp(yes_lps))))
    if no_lps:
        return max(0.0, min(1.0, 1.0 - math.exp(_logsumexp(no_lps))))
    return None


def _parse_structured_score(text: str) -> float | None:
    stripped = text.strip()
    if not stripped:
        return None
    if "{" in stripped and "}" in stripped:
        try:
            obj = json.loads(stripped[stripped.find("{") : stripped.rfind("}") + 1])
            if (
                isinstance(obj, dict)
                and isinstance(obj.get("score"), (int, float))
                and not isinstance(obj["score"], bool)
            ):
                val = float(obj["score"])
                if 0.0 <= val <= 10.0:
                    return max(0.0, min(1.0, val / 10.0))
        except (json.JSONDecodeError, ValueError, TypeError):
            pass
    match = re.search(r"(?<![A-Za-z0-9.])(10(?:\.0+)?|[0-9](?:\.[0-9]+)?)(?![A-Za-z0-9.])", stripped)
    if match:
        val = float(match.group(1))
        if 0.0 <= val <= 10.0:
            return max(0.0, min(1.0, val / 10.0))
    return None


def _score_structured(query: str, document: str, timeout: float) -> float | None:
    prompt = (
        "請評估以下文件段落對查詢問題的相關程度，輸出 JSON 格式 {\"score\": 0到10的數值}。\n"
        f"問題：{query}\n"
        f"段落：{document}\n"
    )
    response = httpx.post(
        f"{config.OLLAMA_URL}/api/generate",
        json={
            "model": config.RERANK_MODEL,
            "prompt": prompt,
            "stream": False,
            "format": _STRUCTURED_SCHEMA,
            "keep_alive": "30m",
            "options": {"temperature": 0, "num_predict": 24},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    return _parse_structured_score(str(payload.get("response", "")))


def score_pairs(query: str, texts: list[str]) -> list[float] | None:
    """對每個 (query, text) 計算 [0.0, 1.0] 相關性分數；失敗或逾時回傳 None。"""
    if not texts:
        return []

    deadline = time.monotonic() + max(float(config.RERANK_TIMEOUT), 0.1)
    scores: list[float] = []
    try:
        for document in texts:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logging.warning("精排推論超過 %ss 上限，優雅降級回 RRF 排序", config.RERANK_TIMEOUT)
                return None
            response = httpx.post(
                f"{config.OLLAMA_URL}/api/generate",
                json={
                    "model": config.RERANK_MODEL,
                    "prompt": _format_qwen3_prompt(query, document),
                    "raw": True,
                    "stream": False,
                    "logprobs": True,
                    "top_logprobs": 10,
                    "keep_alive": "30m",
                    "options": {"temperature": 0, "num_predict": 1},
                },
                timeout=remaining,
            )
            response.raise_for_status()
            data = response.json()

            score = _score_from_logprobs(data)
            if score is None:
                score = _parse_structured_score(str(data.get("response", "")))
            if score is None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    logging.warning("精排結構化回退超過 %ss 上限，優雅降級回 RRF 排序", config.RERANK_TIMEOUT)
                    return None
                score = _score_structured(query, document, remaining)
            if score is None:
                logging.warning("精排模型回傳無法解析的相關性分數，優雅降級回 RRF 排序")
                return None
            scores.append(max(0.0, min(1.0, float(score))))
    except Exception as exc:
        logging.warning("精排呼叫失敗，優雅降級回 RRF 排序：%s", exc)
        return None
    return scores


def _candidate_text(candidate: dict, chunks: list[dict]) -> str | None:
    if isinstance(candidate.get("text"), str) and candidate["text"]:
        return candidate["text"]
    idx = candidate.get("index")
    if not isinstance(idx, int) or idx < 0 or idx >= len(chunks):
        return None
    chunk = chunks[idx]
    if isinstance(chunk, dict):
        heading = str(chunk.get("heading") or "").strip()
        body = str(chunk.get("text") or "")
        return f"{heading}\n{body}".strip() if heading else body
    return str(chunk)


def rerank(
    query: str,
    candidates: list[dict],
    chunks: list[dict],
    top_k: int,
    *,
    enabled: bool | None = None,
    sub_queries: list[str] | None = None,
) -> tuple[list[dict], dict]:
    """對粗排候選進行精排並截斷為 top_k；任何異常情況皆零報錯退回原 RRF 順序。

    當 sub_queries 含多個子問句時，分別對各子問句評分並輪流交錯合併（Sub-Question Balanced Rerank），
    避免複合問句的前半問擠掉後半問的依據段落。
    """
    pure_rag = config.PURE_RAG
    is_enabled = False if pure_rag else (bool(config.RERANK_ENABLED) if enabled is None else bool(enabled))
    meta = {
        "enabled": is_enabled,
        "applied": False,
        "model": config.RERANK_MODEL,
        "candidates": len(candidates),
        "selected": 0,
        "fallback_reason": "",
    }

    if not candidates or top_k <= 0:
        return [], meta | {"fallback_reason": "empty_candidates" if not candidates else "disabled"}

    def fallback(reason: str) -> tuple[list[dict], dict]:
        chosen = [dict(c) for c in candidates[:top_k]]
        return chosen, meta | {"selected": len(chosen), "fallback_reason": reason}

    if pure_rag:
        return fallback("pure_rag")
    if not is_enabled:
        return fallback("disabled")
    if not is_available():
        return fallback("model_unavailable")

    texts: list[str] = []
    for candidate in candidates:
        txt = _candidate_text(candidate, chunks)
        if txt is None:
            return fallback("invalid_candidate")
        texts.append(txt)

    active_subs = [q.strip() for q in (sub_queries or []) if q and q.strip()]
    if len(active_subs) > 1:
        sub_rankings: list[list[tuple[float, int, dict]]] = []
        for sub_q in active_subs:
            sub_scores = score_pairs(sub_q, texts)
            if sub_scores is None or len(sub_scores) != len(candidates):
                return fallback("scoring_failed")
            ranked_sub = [
                (max(0.0, min(1.0, float(score))), orig_pos, candidate)
                for orig_pos, (candidate, score) in enumerate(zip(candidates, sub_scores, strict=True))
            ]
            ranked_sub.sort(key=lambda item: (-item[0], item[1]))
            sub_rankings.append(ranked_sub)

        selected: list[dict] = []
        seen_keys: set[int] = set()
        for pos in range(len(candidates)):
            for ranked_sub in sub_rankings:
                if len(selected) >= top_k:
                    break
                score, orig_pos, candidate = ranked_sub[pos]
                key = candidate.get("index", orig_pos)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                entry = dict(candidate)
                entry["rerank_score"] = round(score, 4)
                entry["rerank_rank"] = len(selected) + 1
                selected.append(entry)
            if len(selected) >= top_k:
                break
        return selected, meta | {"applied": True, "selected": len(selected), "fallback_reason": ""}

    scores = score_pairs(query, texts)
    if scores is None or len(scores) != len(candidates):
        return fallback("scoring_failed")

    scored = [
        (max(0.0, min(1.0, float(score))), orig_pos, candidate)
        for orig_pos, (candidate, score) in enumerate(zip(candidates, scores, strict=True))
    ]
    scored.sort(key=lambda item: (-item[0], item[1]))

    selected = []
    for rank_idx, (score, _, candidate) in enumerate(scored[:top_k], start=1):
        entry = dict(candidate)
        entry["rerank_score"] = round(score, 4)
        entry["rerank_rank"] = rank_idx
        selected.append(entry)

    return selected, meta | {"applied": True, "selected": len(selected), "fallback_reason": ""}
