"""步驟八：用程式檢查引用，不靠模型自律。

兩道檢查：引用編號必須真的存在；句子裡的數字、日期、金額必須出現在它引用的段落。
"""

import re

from .textnorm import facts, quantities

# 「1. …」「(2)」「[資料3]」這類是編號，不是文件裡的數值
MARKERS = re.compile(
    r"(?:^|(?<=[。；：\n]))\s*[（(]?\d{1,2}(?:[）)、]|\.(?!\d))"
    r"|[\[【（(]\s*(?:資料|來源|編號)[^\]】）)]*[\]】）)]|\[\d+\]|資料\s*(?:編號\s*)?\d+"
)


def _units_for(value: str, qmap: dict[str, set[str]]) -> set[str]:
    return {unit for unit, values in qmap.items() if unit and value in values}


def check(sentences: list[dict], passages: list[dict], question: str) -> list[dict]:
    """回傳每句的 text、sources、unsupported（找不到依據的數值）。"""
    # 使用 model_text（已被公告修改的舊句不會拿來替舊數字背書），且排除 old_version 對照段
    by_number = {
        p["n"]: f"{p['context']}\n{p.get('model_text', p['text'])}"
        for p in passages
        if p.get("role") != "old_version"
    }
    facts_by_n = {n: facts(body) for n, body in by_number.items()}
    quant_by_n = {n: quantities(body) for n, body in by_number.items()}
    asked = facts(question)  # 使用者自己講的數字不必在文件裡
    checked = []
    for item in sentences:
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        clean_text = MARKERS.sub(" ", text)
        sources = [n for n in dict.fromkeys(item.get("sources", [])) if n in by_number]
        needed = facts(clean_text) - asked
        have = set().union(*(facts_by_n[n] for n in sources)) if sources else set()
        missing = needed - have
        if missing:
            # 模型偶爾標錯段落編號：只有別段同時出現該數值且單位不相衝突時，才補引用那一段
            sent_quant = quantities(clean_text)
            for number in by_number:
                if number in sources:
                    continue
                matched = set()
                for val in missing & facts_by_n[number]:
                    s_units = _units_for(val, sent_quant)
                    p_units = _units_for(val, quant_by_n[number])
                    if not (s_units and p_units and s_units.isdisjoint(p_units)):
                        matched.add(val)
                if matched:
                    sources.append(number)
                    missing -= matched
                if not missing:
                    break
        checked.append({"text": text, "sources": sources, "unsupported": sorted(missing), "uncited": not sources})
    return checked


def usable(checked: list[dict]) -> list[dict]:
    """沒有任何來源、或數值查無依據的句子不能當答案。"""
    return [s for s in checked if not s["uncited"] and not s["unsupported"]]
