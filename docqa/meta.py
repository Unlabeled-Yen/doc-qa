"""步驟三：抽出文件的標題、版本號、生效日、公告日和文號。

為什麼：判斷「哪一版是現行的」是日期比較，程式做得又快又穩，不需要問模型。
抽錯時使用者可以在介面上改。
"""

import re
import unicodedata
from pathlib import Path

from .parse import Line
from .textnorm import DATE, chinese_to_int, to_date

VERSION_LABEL = re.compile(r"(?:版本|版次|Version)\s*[:：]?\s*(?:第)?\s*[vV]?\s*(\d+(?:\.\d+)*)", re.I)
VERSION_NTH = re.compile(r"第\s*([一二三四五六七八九十\d]+)\s*版")
VERSION_V = re.compile(r"(?<![A-Za-z0-9])[vV](\d+(?:\.\d+)*)(?![A-Za-z0-9])")
DOC_NO = re.compile(r"(?:文號|公告編號|文件編號|編號)\s*[:：]\s*([^\s，。；）)]+)")
EFFECTIVE = re.compile(r"生效|施行|實施|起適用")
ANNOUNCED = re.compile(r"公告日|公布日|發布|發佈|發文|核定|訂定|修訂日|修正日|日期")


def title_key(title: str) -> str:
    """同一份規範的不同版本要得到同一個 key，所以拿掉版本、年度和標點。"""
    text = unicodedata.normalize("NFKC", title)
    text = re.sub(r"[（(][^（()）]*(版|年|[vV]\d|修訂|修正|現行|舊)[^（()）]*[）)]", "", text)
    text = re.sub(r"第\s*[一二三四五六七八九十\d]+\s*版|[vV]\d+(\.\d+)*|版本\s*[:：]?\s*\d+(\.\d+)*", "", text)
    text = re.sub(r"(中華民國|民國)?\s*\d{2,4}\s*年度?(版)?|\d{4}[-_]?\d{2}[-_]?\d{2}", "", text)
    text = re.sub(r"(最新|修訂|修正|新|舊|現行)版", "", text)
    return re.sub(r"[\W_]", "", text).lower()


def _dates(line: str) -> list:
    return [d for d in (to_date(*m.groups()) for m in DATE.finditer(unicodedata.normalize("NFKC", line))) if d]


def extract(filename: str, lines: list[Line]) -> dict:
    texts = [t for _, t in lines]
    head = texts[:25]
    title = Path(filename).stem
    for text in head[:8]:
        candidate = text.lstrip("# ").strip()
        if 3 <= len(candidate) <= 60 and not re.match(r"^[^：:]{1,8}[：:]", candidate) and "。" not in candidate:
            title = candidate
            break
    subject = next((t for t in head if re.match(r"^\s*(主旨|主題)\s*[:：]", t)), "")
    if title_key(title) in {"公告", "通知", "通告", ""} or title.endswith(("公司公告", "部公告")):
        if subject:
            title = re.split(r"[:：]", subject, maxsplit=1)[1].strip().rstrip("。")[:60]

    version = ""
    for source in [title, *head, Path(filename).stem]:
        match = VERSION_LABEL.search(source) or VERSION_V.search(source)
        if match:
            version = match.group(1)
            break
        match = VERSION_NTH.search(source)
        if match:
            version = str(chinese_to_int(match.group(1)))
            break

    effective = announced = None
    for text in texts:
        found = _dates(text)
        if not found:
            continue
        if effective is None and EFFECTIVE.search(text):
            # 「公告日期：A　生效日期：B」同一行時，取「生效」字樣旁的日期
            position = EFFECTIVE.search(text).start()
            matches = list(DATE.finditer(text))
            nearest = min(matches, key=lambda m: min(abs(m.start() - position), abs(m.end() - position)), default=None)
            effective = to_date(*nearest.groups()) if nearest else found[0]
    for text in head:
        found = _dates(text)
        if found and ANNOUNCED.search(text) and not re.match(r"^\s*(生效|施行|實施)", text):
            announced = found[0]
            break

    doc_no = next((m.group(1) for t in head if (m := DOC_NO.search(t))), "")
    return {
        "title": title,
        "version": version,
        "effective_date": effective.isoformat() if effective else "",
        "announce_date": announced.isoformat() if announced else "",
        "doc_no": doc_no,
    }
