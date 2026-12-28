"""一個指令跑完全部評測，把真實結果寫進 docs/test-report.md。

執行：uv run python -m eval.run_eval --kb qingyu（或 yuecheng）
其他文件與題目：uv run python -m eval.run_eval --docs 資料夾 --questions 題目.json
"""

import argparse
import json
import platform
import re
from datetime import datetime
from pathlib import Path

from docqa import config
from docqa.pipeline import STATUS_LABEL, answer_question
from docqa.textnorm import normalize

from .common import fresh_index

REPORT = config.ROOT / "docs" / "test-report.md"


def plain(text: str) -> str:
    return re.sub(r"\s|(?<=\d),(?=\d{3})", "", normalize(text))  # 「四年」和「4年」視為相同


def has(option: str, text: str) -> bool:
    """包含比對，但開頭或結尾是數字時，前後不能緊接著其他數字。"""
    pattern = re.escape(option)
    if option[:1].isdigit():
        pattern = r"(?<![\d.])" + pattern
    if option[-1:].isdigit():
        pattern += r"(?![\d.])"
    return re.search(pattern, text) is not None


def conclusion(result: dict) -> str:
    return " ".join(s["text"] for s in result["sentences"] if not s["uncited"] and not s["unsupported"])


def visible(result: dict) -> str:
    """使用者在畫面上看得到的答案內容。"""
    parts = [conclusion(result), *result["notes"]]
    parts += [x["text"] for pair in result["conflicts"] for x in pair]
    parts += [f"{i['old']} {i['new']}" for c in result["changes"] for i in c["items"]]
    return " ".join(parts)


def judge(item: dict, result: dict) -> list[str]:
    """回傳不通過的原因；空清單代表通過。"""
    reasons = []
    status = result["status"]
    if status != item["expected_status"]:
        reasons.append(f"狀態應為「{STATUS_LABEL[item['expected_status']]}」，實際「{STATUS_LABEL[status]}」")
    shown, said = plain(visible(result)), plain(conclusion(result))
    for i, group in enumerate(item["must_include"]):
        options = [plain(g) for g in group.split("|")]
        if not any(has(o, shown) for o in options):
            reasons.append(f"缺少「{group}」")
        elif i == 0 and item["expected_status"] in ("grounded", "version") and not any(has(o, said) for o in options):
            reasons.append(f"結論句沒有講出「{group}」")
    for word in item["must_not_include"]:
        if has(plain(word), said):
            reasons.append(f"結論不該出現「{word}」")
    if item["expected_status"] != "insufficient" and item["expected_sources"]:
        cited = {n for s in result["sentences"] for n in s["sources"]}
        cited |= {x["source"] for pair in result["conflicts"] for x in pair}
        cited |= {n for c in result["changes"] for n in c["old_sources"] + c["new_sources"]}
        files = {s["filename"] for s in result["sources"] if s["n"] in cited}
        missing = [f for f in item["expected_sources"] if f not in files]
        if missing:
            reasons.append("沒有引用 " + "、".join(missing))
    return reasons


def run(questions: list[dict]) -> list[dict]:
    rows = []
    for item in questions:
        result = answer_question(item["question"], item.get("history"))
        reasons = judge(item, result)
        retrieved = {s["filename"] for s in result["sources"] if s["role"] == "retrieved"}
        hit = all(f in retrieved for f in item["expected_sources"]) if item["expected_sources"] else None
        rows.append({"item": item, "result": result, "reasons": reasons, "retrieval_hit": hit})
        seconds = result["timing"]["total"] / 1000
        print(f"{'通過' if not reasons else '失敗'} {item['id']} {seconds:.1f}s {'；'.join(reasons)}", flush=True)
    return rows


def brief(result: dict) -> str:
    if result["status"] == "conflict":
        text = " ↔ ".join(x["text"] for x in result["conflicts"][0])
    elif result["status"] == "insufficient":
        text = "拒答：" + result["missing"]
    else:
        text = conclusion(result)
        items = [i for c in result["changes"] for i in c["items"]]
        if items:
            text += f"（舊：{items[0]['old']}）"
    text = text.replace("\n", " ").replace("|", "／")
    return text[:110] + ("…" if len(text) > 110 else "")


def markdown(rows: list[dict]) -> str:
    total = len(rows)
    passed = sum(not r["reasons"] for r in rows)
    hits = [r["retrieval_hit"] for r in rows if r["retrieval_hit"] is not None]
    seconds = sorted(r["result"]["timing"]["total"] / 1000 for r in rows)
    tokens_in = sum(r["result"]["tokens"]["input"] for r in rows)
    tokens_out = sum(r["result"]["tokens"]["output"] for r in rows)
    out = [
        f"執行時間：{datetime.now():%Y-%m-%d %H:%M}｜模型：{config.LLM_MODEL}＋{config.EMBED_MODEL}｜"
        f"機器：{platform.system()} {platform.machine()}",
        "",
        f"- **通過 {passed} / {total} 題**",
        f"- 檢索命中率（預期文件都在前 {config.TOP_K} 名）：{sum(hits)} / {len(hits)}",
        f"- 回應時間：中位數 {seconds[len(seconds) // 2]:.1f} 秒，最慢 {seconds[-1]:.1f} 秒",
        f"- token：輸入 {tokens_in:,}、輸出 {tokens_out:,}（本機模型，沒有金錢成本）",
        "",
        "| 情境 | 通過 |",
        "| --- | --- |",
    ]
    for category in dict.fromkeys(r["item"]["category"] for r in rows):
        group = [r for r in rows if r["item"]["category"] == category]
        out.append(f"| {category} | {sum(not r['reasons'] for r in group)} / {len(group)} |")
    out += ["", "| 題號 | 問題 | 預期 | 實際 | 結果 | 檢索 | 秒 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        item, result = r["item"], r["result"]
        expected = STATUS_LABEL[item["expected_status"]]
        if item["must_include"]:
            expected += "：" + "、".join(g.split("|")[0] for g in item["must_include"])
        verdict = "通過" if not r["reasons"] else "**失敗**：" + "；".join(r["reasons"]).replace("|", "／")
        hit = {True: "中", False: "未中", None: "—"}[r["retrieval_hit"]]
        out.append(
            f"| {item['id']} | {item['question']} | {expected} | {STATUS_LABEL[result['status']]}：{brief(result)} "
            f"| {verdict} | {hit} | {result['timing']['total'] / 1000:.1f} |"
        )
    return "\n".join(out)


def write_report(kb: str, rows: list[dict]) -> None:
    """把這次結果換進報告裡屬於這個知識庫的區段，手寫的分析保留不動。"""
    start, end = f"<!-- results:{kb}:start -->", f"<!-- results:{kb}:end -->"
    text = REPORT.read_text(encoding="utf-8") if REPORT.exists() else "# 測試驗證報告\n"
    if start not in text:
        text += f"\n## 評測結果：{config.KNOWLEDGE_BASES[kb][0]}\n\n{start}\n{end}\n"
    head, rest = text.split(start, 1)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(f"{head}{start}\n{markdown(rows)}\n{end}{rest.split(end, 1)[1]}", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb", choices=[k for k, v in config.KNOWLEDGE_BASES.items() if v[1]], default="qingyu")
    parser.add_argument("--docs", type=Path, help="改用其他文件資料夾")
    parser.add_argument("--questions", type=Path, help="改用其他題目檔")
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument("--save", type=Path, help="把完整結果另存成 JSON")
    args = parser.parse_args()
    _, folder, questions = config.KNOWLEDGE_BASES[args.kb]
    fresh_index(args.docs or folder)
    rows = run(json.loads((args.questions or questions).read_text(encoding="utf-8")))
    print(f"\n通過 {sum(not r['reasons'] for r in rows)} / {len(rows)}")
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    if not args.no_report and not (args.docs or args.questions):
        write_report(args.kb, rows)
        print(f"結果已寫入 {REPORT.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
