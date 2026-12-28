"""步驟八：用程式檢查引用，不靠模型自律。

兩道檢查：引用編號必須真的存在；句子裡的數字、日期、金額必須出現在它引用的段落。
"""

import re

from .textnorm import facts

# 「1. …」「(2)」「[資料3]」這類是編號，不是文件裡的數值
MARKERS = re.compile(
    r"(?:^|(?<=[。；：\n]))\s*[（(]?\d{1,2}(?:[）)、]|\.(?!\d))|[\[【（(]\s*(?:資料|來源|編號)[^\]】）)]*[\]】）)]|\[\d+\]|資料\s*(?:編號\s*)?\d+"
)


def check(sentences: list[dict], passages: list[dict], question: str) -> list[dict]:
    """回傳每句的 text、sources、unsupported（找不到依據的數值）。"""
    by_number = {p["n"]: f"{p['context']}\n{p['text']}" for p in passages}
    asked = facts(question)  # 使用者自己講的數字不必在文件裡
    checked = []
    for item in sentences:
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        sources = [n for n in dict.fromkeys(item.get("sources", [])) if n in by_number]
        needed = facts(MARKERS.sub(" ", text)) - asked
        have = set().union(*(facts(by_number[n]) for n in sources)) if sources else set()
        missing = needed - have
        if missing:  # 模型標錯編號時，若別段確實寫了，改引用那一段
            for number, body in by_number.items():
                if number not in sources and missing & facts(body):
                    sources.append(number)
                    missing -= facts(body)
                if not missing:
                    break
        checked.append({"text": text, "sources": sources, "unsupported": sorted(missing), "uncited": not sources})
    return checked


def usable(checked: list[dict]) -> list[dict]:
    """沒有任何來源、或數值查無依據的句子不能當答案。"""
    return [s for s in checked if not s["uncited"] and not s["unsupported"]]
