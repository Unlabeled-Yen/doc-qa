"""規模量測：約 400 份、數千段假文件時，程式本身花多少時間。

執行：uv run python -m eval.scale_test
向量和模型回覆用假的（不呼叫 Ollama），量的是版本比對、BM25、檢索這些會隨文件數成長的部分。
模型生成時間只和交給它的段落數有關，和文件總數無關。
"""

import random
import tempfile
import time
from pathlib import Path

import numpy as np

from docqa import config, llm, store
from docqa.ingest import ingest
from docqa.pipeline import Index, answer_question

WORDS = "申請 核准 主管 期限 費用 設備 報修 會議 紀錄 倉儲 出貨 品質 檢驗 客戶 合約 付款 教育 訓練 盤點 門禁".split()


def fake_embed(texts):
    rng = np.random.default_rng(len(texts[0]) if texts else 0)
    matrix = rng.standard_normal((len(texts), 1024)).astype(np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def fake_chat(system, user, schema):
    if "answers" in schema["properties"]:
        return {"answers": False, "answer": ""}, {}
    return {"answerable": False, "missing": "", "sentences": []}, {}


def make_doc(n: int) -> str:
    random.seed(n)
    kind = random.choice(["作業規範", "會議紀錄", "公告", "技術通報"])
    lines = [f"第{n}號{random.choice(WORDS)}{kind}", f"生效日期：2026-0{random.randint(1, 9)}-01"]
    if kind == "公告" and n > 20:
        lines.append(f"本公告修正第{n - 7}號文件，詳見說明。")
    for article in range(1, 11):
        body = "".join(random.choices(WORDS, k=40))
        lines += [f"第{article}條 {random.choice(WORDS)}", f"{body}，期限為{random.randint(1, 30)}日。"]
    return "\n".join(lines)


def main() -> None:
    llm.embed, llm.chat_json = fake_embed, fake_chat
    config.DB_PATH = Path(tempfile.mkdtemp(prefix="docqa-scale-")) / "scale.sqlite"
    config.MIN_VECTOR_SCORE = -1
    started = time.perf_counter()
    for n in range(400):
        ingest(f"doc{n}.txt", make_doc(n).encode())
    imported = time.perf_counter() - started
    chunks = len(store.load_chunks()[0])
    started = time.perf_counter()
    Index.current()
    built = time.perf_counter() - started
    times = []
    for _ in range(5):
        started = time.perf_counter()
        answer_question("設備報修的期限是幾日？")
        times.append(time.perf_counter() - started)
    print(f"文件 400 份、段落 {chunks} 段")
    print(f"解析與寫入（不含向量）：{imported:.1f} 秒")
    print(f"文件有變動後重建索引與版本關係：{built:.2f} 秒")
    print(f"每次提問的程式時間（不含模型）：中位數 {sorted(times)[2]:.3f} 秒")


if __name__ == "__main__":
    main()
