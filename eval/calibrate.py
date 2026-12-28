"""量拒答門檻：比較「文件答得出來」和「完全無關」的問題，最相似段落的分數分布。

執行：uv run python -m eval.calibrate
題目放在 calibration.json，刻意和評測題分開，避免拿考題調參數。
"""

import json
from pathlib import Path

from docqa import config, llm
from docqa.pipeline import Index

from .common import fresh_index


def main() -> None:
    fresh_index()
    index = Index.current()
    questions = json.loads((Path(__file__).parent / "calibration.json").read_text(encoding="utf-8"))
    vectors = index.vectors[index.active_ids]
    rows = []
    for item in questions:
        score = float((vectors @ llm.embed([item["question"]])[0]).max())
        rows.append((score, item["relevant"], item["question"]))
    print("\n分數　　相關？　問題")
    for score, relevant, question in sorted(rows, reverse=True):
        print(f"{score:.3f}　{'是' if relevant else '否'}　{question}")
    low = min(s for s, r, _ in rows if r)
    high = max(s for s, r, _ in rows if not r)
    print(f"\n相關問題最低分 {low:.3f}，無關問題最高分 {high:.3f}，目前門檻 {config.MIN_VECTOR_SCORE}")


if __name__ == "__main__":
    main()
