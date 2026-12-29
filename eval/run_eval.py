"""一個指令跑完全部評測，把真實結果寫進 docs/test-report.md。

執行：uv run python -m eval.run_eval --kb yuecheng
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


def _expand_wan_yi(match: re.Match[str]) -> str:
    val = float(match.group(1).replace(",", "")) * (10_000 if match.group(2) == "萬" else 100_000_000)
    return str(int(val)) if val.is_integer() else f"{val:g}"


def plain(text: str) -> str:
    # 先展開「2 萬元」「2萬」「兩萬」這類數值，避免 normalize() 把空白後的「萬」單獨轉成 10000 變成 210000
    expanded = re.sub(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*([萬億])", _expand_wan_yi, text)
    cleaned = re.sub(r"\s|(?<=\d),(?=\d{3})", "", normalize(expanded))  # 「四年」和「4年」視為相同
    return re.sub(r"(?<=\d)\.0+(?!\d)", "", cleaned)  # 「60.0」和「60」視為相同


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
    for calc in result.get("calculations", []):
        parts.append(
            " ".join(
                str(calc.get(k, ""))
                for k in ("label", "formatted", "expression", "basis_quote")
                if calc.get(k)
            )
        )
    return " ".join(parts)


def judge(item: dict, result: dict) -> list[str]:
    """回傳不通過的原因；空清單代表通過。"""
    reasons = []
    status = result["status"]
    allowed_statuses = [s.strip() for s in item["expected_status"].split("|") if s.strip()]
    if status not in allowed_statuses:
        expected_labels = "／".join(STATUS_LABEL[s] for s in allowed_statuses)
        reasons.append(f"狀態應為「{expected_labels}」，實際「{STATUS_LABEL[status]}」")
    calc_summary = " ".join(
        f"{c.get('label', '')} {c.get('formatted', '')}" for c in result.get("calculations", [])
    )
    shown, said = plain(visible(result)), plain(conclusion(result))
    said_with_calc = plain(f"{conclusion(result)} {calc_summary}".strip())
    for i, group in enumerate(item["must_include"]):
        options = [plain(g) for g in group.split("|")]
        if not any(has(o, shown) for o in options):
            reasons.append(f"缺少「{group}」")
        elif (
            i == 0
            and any(s in ("grounded", "version") for s in allowed_statuses)
            and not any(has(o, said_with_calc) for o in options)
        ):
            reasons.append(f"結論句沒有講出「{group}」")
    for word in item["must_not_include"]:
        if has(plain(word), said):
            reasons.append(f"結論不該出現「{word}」")
    if status != "insufficient" and "insufficient" not in allowed_statuses and item["expected_sources"]:
        cited = {n for s in result["sentences"] for n in s["sources"]}
        cited |= {x["source"] for pair in result["conflicts"] for x in pair}
        cited |= {n for c in result["changes"] for n in c["old_sources"] + c["new_sources"]}
        cited |= {c["source_n"] for c in result.get("calculations", []) if c.get("source_n")}
        files = {s["filename"] for s in result["sources"] if s["n"] in cited}
        missing = [
            group
            for group in item["expected_sources"]
            if not any(opt.strip() in files for opt in group.split("|") if opt.strip())
        ]
        if missing:
            reasons.append("沒有引用 " + "、".join(missing))
    return reasons


def _write_json(path: Path, rows: list[dict]) -> None:
    """先寫暫存檔再覆蓋，中途被中斷也不會把結果檔寫壞。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def run(questions: list[dict], save_path: Path | None = None, resume: bool = False) -> list[dict]:
    done: dict[str, dict] = {}
    if resume and save_path and save_path.exists():
        for prev in json.loads(save_path.read_text(encoding="utf-8")):
            done[prev["item"]["id"]] = prev
        if done:
            print(f"從 {save_path} 續跑，略過已完成 {len(done)} 題", flush=True)
    rows = []
    for item in questions:
        if item["id"] in done:
            prev = done[item["id"]]
            rows.append(prev)
            seconds = prev["result"]["timing"]["total"] / 1000
            verdict = "通過" if not prev["reasons"] else f"失敗 {'；'.join(prev['reasons'])}"
            print(f"續跑 {item['id']} {seconds:.1f}s（{verdict}）", flush=True)
            continue
        result = answer_question(item["question"], item.get("history"))
        reasons = judge(item, result)
        retrieved = {s["filename"] for s in result["sources"] if s["role"] in ("retrieved", "wiki")}
        hit = (
            all(
                any(opt.strip() in retrieved for opt in group.split("|") if opt.strip())
                for group in item["expected_sources"]
            )
            if item["expected_sources"]
            else None
        )
        rows.append({"item": item, "result": result, "reasons": reasons, "retrieval_hit": hit})
        if save_path:
            seen = {r["item"]["id"] for r in rows}
            _write_json(save_path, rows + [r for qid, r in done.items() if qid not in seen])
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
        calcs = result.get("calculations", [])
        if calcs:
            text += f"｜試算：{calcs[0].get('formatted', '')}"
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
        expected = "／".join(STATUS_LABEL[s.strip()] for s in item["expected_status"].split("|") if s.strip())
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb", choices=[k for k, v in config.KNOWLEDGE_BASES.items() if v[1]], default="yuecheng")
    parser.add_argument("--docs", type=Path, help="改用其他文件資料夾")
    parser.add_argument("--questions", type=Path, help="改用其他題目檔")
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument("--save", type=Path, help="每題完成後即時寫入的 JSON 結果檔")
    parser.add_argument("--resume", action="store_true", help="搭配 --save，跳過結果檔裡已完成的題目")
    parser.add_argument("--ids", help="只跑指定題號，用逗號分隔（例：V4,C2,X3）；不會覆寫報告")
    parser.add_argument("--reuse-db", action="store_true", help="複製既有 var/<kb>.sqlite 到暫存目錄執行，免重算向量")
    parser.add_argument("--model", help="覆寫本次評測使用之推理模型（例如 qwen3:8b）")
    parser.add_argument("--pure-rag", action="store_true", help="純 RAG 基準模式（關閉 Wiki／Reranker／Calculator）")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.resume and not args.save:
        parser.error("--resume 需要搭配 --save")
    if args.model:
        config.LLM_MODEL = args.model.strip()
    if args.pure_rag:
        config.PURE_RAG = True
    _, folder, questions_path = config.KNOWLEDGE_BASES[args.kb]
    questions = json.loads((args.questions or questions_path).read_text(encoding="utf-8"))
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        questions = [q for q in questions if q["id"] in wanted]
    existing_db = config.DB_DIR / f"{args.kb}.sqlite"
    config.KB = "" if args.docs else args.kb
    if args.reuse_db and not args.docs and existing_db.exists():
        import shutil
        import tempfile

        tmp_db = Path(tempfile.mkdtemp(prefix="docqa-eval-reuse-")) / f"{args.kb}.sqlite"
        shutil.copy2(existing_db, tmp_db)
        config.DB_PATH = tmp_db
        print(f"  使用既有索引副本：{existing_db.relative_to(config.ROOT)}", flush=True)
    else:
        fresh_index(args.docs or folder)
    rows = run(questions, save_path=args.save, resume=args.resume)
    print(f"\n通過 {sum(not r['reasons'] for r in rows)} / {len(rows)}", flush=True)
    if args.save:
        _write_json(args.save, rows)
    if not args.no_report and not (args.docs or args.questions or args.ids):
        write_report(args.kb, rows)
        print(f"結果已寫入 {REPORT.relative_to(config.ROOT)}", flush=True)


if __name__ == "__main__":
    main()
