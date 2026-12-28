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
    # 完整日期不拿掉：週會紀錄、月報這類定期文件是不同文件，不是同一份的新舊版
    text = re.sub(r"(中華民國|民國)?\s*(?<!\d)\d{2,4}\s*年度?版", "", text)
    text = re.sub(r"(最新|修訂|修正|新|舊|現行)版", "", text)
    return re.sub(r"[\W_]", "", text).lower()


def _dates(line: str) -> list:
    return [d for d in (to_date(*m.groups()) for m in DATE.finditer(unicodedata.normalize("NFKC", line))) if d]


# 文件開頭常見的資料欄（含 Markdown 的 --- 區塊），中英文欄名都認
FIELDS = {
    "title": "title|標題",
    "version": "version|版本|版次",
    "effective_date": "effective_date|effective|生效日期|生效日|施行日期|實施日期",
    "announce_date": "announce_date|date|公告日期|公告日|發布日期|發文日期",
    "doc_no": "doc_id|doc_no|文號|公告編號|文件編號",
    "status": "status|狀態|文件狀態",
}
VOID = re.compile(r"廢止|撤回|作廢|失效|obsolete|revoked|withdrawn|superseded|deprecated", re.I)
DRAFT = re.compile(r"草案|提案|討論稿|徵求意見|draft|proposal", re.I)


def header_fields(texts: list[str]) -> dict:
    found = {}
    for line in texts[:20]:
        for field, names in FIELDS.items():
            match = re.match(rf"^\s*[-*|]?\s*(?:\*\*)?(?:{names})(?:\*\*)?\s*[:：|]\s*(.+?)\s*\|?\s*$", line, re.I)
            if match:
                found.setdefault(field, match.group(1).strip().strip("\"'*"))
    return found


def document_status(declared: str, title: str) -> str:
    """回傳 ""（有效）、"void"（已廢止或撤回）、"draft"（草案、提案，不等於決議）。"""
    if VOID.search(declared) or re.search(r"[（(]\s*已(廢止|撤回|作廢)", title):
        return "void"
    if DRAFT.search(declared) or (DRAFT.search(title) and "決議" not in title):
        return "draft"
    return ""


def extract(filename: str, lines: list[Line]) -> dict:
    texts = [t for _, t in lines]
    fields = header_fields(texts)
    head = texts[:25]
    title = Path(filename).stem
    for text in head[:8]:
        candidate = text.lstrip("# ").strip()
        if (
            3 <= len(candidate) <= 60
            and candidate != "---"
            and not re.match(r"^[^：:]{1,8}[：:]", candidate)
            and "。" not in candidate
        ):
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

    # 資料欄寫明的值優先於從內文猜的
    title = fields.get("title", title)
    if "version" in fields:
        number = re.search(r"\d+(?:\.\d+)*", fields["version"])
        version = number.group() if number else version
    for name in ("effective_date", "announce_date"):
        dated = _dates(fields.get(name, ""))
        if dated:
            effective = dated[0] if name == "effective_date" else effective
            announced = dated[0] if name == "announce_date" else announced
    doc_no = fields.get("doc_no", doc_no)
    return {
        "status": document_status(fields.get("status", ""), title),
        "title": title,
        "version": version,
        "effective_date": effective.isoformat() if effective else "",
        "announce_date": announced.isoformat() if announced else "",
        "doc_no": doc_no,
    }
