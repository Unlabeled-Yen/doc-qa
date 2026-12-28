"""步驟一：把檔案變成乾淨的文字行，每行記得自己在第幾頁。

為什麼：PDF 是排版格式，不是文章。一句話會被換行切斷，每頁還重複頁首頁尾；
不先清掉，切段和檢索都會被干擾。
"""

import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium

from . import config


class ParseError(ValueError):
    """檔案無法使用；訊息直接給使用者看。"""


Line = tuple[int | None, str]  # （頁碼, 文字）；純文字檔沒有頁碼

HEADING = re.compile(
    r"^(#{1,6}\s*\S.*"
    r"|第\s*[一二三四五六七八九十百零〇\d]+\s*[章節條](?![款項文次]).*"
    r"|[一二三四五六七八九十]+\s*、.*)$"
)
ITEM = re.compile(r"^([（(][一二三四五六七八九十\d]+[）)]|\d+\s*[.、)）](?!\d)|[-*•●○‧・|])")
FIELD = re.compile(r"^[^，。；：:]{1,8}[：:]")  # 「生效日期：…」這類欄位行
END = "。！？；：!?;:"
BANNER = re.compile(
    r"內部文件|內部規章|內部規範|內部資料|僅供內部|禁止外流|機密文件|版權所有|請勿翻印|Confidential", re.I
)


def check_upload(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXT:
        raise ParseError(f"不支援 {ext or '沒有副檔名的'} 檔案，只接受 PDF、TXT、MD。")
    if not data:
        raise ParseError("這是空檔案。")
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise ParseError(f"檔案超過 {config.MAX_FILE_MB} MB 上限。")
    return ext


def strip_frontmatter(lines: list[Line]) -> list[Line]:
    """切段前移除 Markdown 開頭的 YAML frontmatter（--- ... ---），避免鍵值字串干擾檢索。"""
    if len(lines) < 3 or lines[0][1].strip() != "---":
        return lines
    for i in range(1, min(len(lines), 30)):
        if lines[i][1].strip() == "---":
            return lines[i + 1 :] or lines
    return lines


def parse(filename: str, data: bytes) -> tuple[list[Line], list[str]]:
    """回傳（文字行, 提醒訊息）。"""
    ext = check_upload(filename, data)
    notes: list[str] = []
    if ext == ".pdf":
        pages = _pdf_pages(data, notes)
        lines = _join_wrapped(_drop_headers_footers(pages))
    else:
        lines = [(None, s.strip()) for s in _decode(data).splitlines() if s.strip()]
    if not any(text for _, text in lines):
        raise ParseError("檔案裡沒有可讀的文字內容。")
    return lines, notes


def _decode(data: bytes) -> str:
    if b"\x00" in data[:4096] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ParseError("這看起來是二進位檔，不是純文字檔。")
    for encoding in ("utf-8-sig", "utf-16", "cp950"):
        if encoding == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
            continue
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ParseError("無法辨識文字編碼，請另存成 UTF-8 再匯入。")


def _pdf_pages(data: bytes, notes: list[str]) -> list[list[str]]:
    try:
        pdf = pdfium.PdfDocument(data)
        count = len(pdf)
    except Exception as exc:  # pdfium 的錯誤型別不固定
        raise ParseError("PDF 打不開：檔案可能損毀或有密碼保護。") from exc
    if count > config.MAX_PAGES:
        raise ParseError(f"PDF 超過 {config.MAX_PAGES} 頁上限。")
    pages = []
    for number in range(count):
        page = pdf[number]
        text = page.get_textpage().get_text_range()
        if len(re.sub(r"\s", "", text)) < 10:  # 幾乎沒有文字層，視為掃描頁
            ocr = _ocr(page)
            if ocr:
                text = ocr
                notes.append(f"第 {number + 1} 頁沒有文字層，已用 OCR 辨識，請抽查內容是否正確。")
            elif not text.strip():
                notes.append(f"第 {number + 1} 頁沒有可讀文字，已略過。")
        pages.append([s.strip() for s in text.splitlines() if s.strip()])
    if not any(pages):
        hint = "" if shutil.which("tesseract") else "安裝 tesseract 與繁中語言包後可做 OCR。"
        raise ParseError(f"這份 PDF 沒有文字層（可能是掃描影像），無法擷取內容。{hint}")
    return pages


def _ocr(page) -> str:
    """掃描頁轉成圖片交給 tesseract；沒裝就回空字串。"""
    if not shutil.which("tesseract"):
        return ""
    with tempfile.TemporaryDirectory() as folder:
        image = Path(folder) / "page.ppm"
        _save_ppm(page.render(scale=300 / 72), image)
        result = subprocess.run(
            ["tesseract", str(image), "stdout", "-l", "chi_tra+eng", "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=120,
        )
    if result.returncode != 0:
        return ""
    # tesseract 會在中文字之間塞空白，要拿掉
    text = re.sub(r"(?<=[^\x00-\x7f])[ \t]+(?=[^\x00-\x7f])", "", result.stdout)
    return text if len(re.sub(r"\s", "", text)) >= 10 else ""


def _save_ppm(bitmap, path: Path) -> None:
    """不靠 Pillow，直接把點陣圖寫成 PPM。"""
    width, height, stride, channels = bitmap.width, bitmap.height, bitmap.stride, bitmap.n_channels
    buffer = bytes(bitmap.buffer)
    rgb = bytearray()
    for y in range(height):
        row = buffer[y * stride : y * stride + width * channels]
        pixels = bytearray(width * 3)
        pixels[0::3] = row[2::channels]  # pdfium 預設是 BGR 順序
        pixels[1::3] = row[1::channels]
        pixels[2::3] = row[0::channels]
        rgb += pixels
    path.write_bytes(f"P6 {width} {height} 255\n".encode() + bytes(rgb))


def _drop_headers_footers(pages: list[list[str]]) -> list[list[str]]:
    """每頁最上與最下兩行中，重複出現在過半頁面的，就是頁首頁尾。"""

    def shape(line: str) -> str:
        # 只有像頁碼的行才忽略數字差異，否則「項目1」「項目2」這種正文會被當成頁首刪掉
        return re.sub(r"\d+", "#", line) if re.search(r"頁|page|\d\s*/\s*\d", line, re.I) else line

    edges = Counter()
    for lines in pages:
        edges.update({shape(s) for s in lines[:2] + lines[-2:]})
    repeated = {s for s, n in edges.items() if len(pages) > 1 and n >= max(2, len(pages) // 2 + 1)}
    page_number = re.compile(r"^(第\s*\d+\s*頁.*|[-–—]?\s*\d+\s*[-–—]?|\d+\s*/\s*\d+|Page \d+.*)$", re.I)
    cleaned = []
    for lines in pages:
        kept = []
        for i, line in enumerate(lines):
            at_edge = i < 2 or i >= len(lines) - 2
            banner = BANNER.search(line) and len(line) <= 40 and line[-1] not in END  # 單頁文件的頁首
            if at_edge and (shape(line) in repeated or page_number.match(line) or banner):
                continue
            kept.append(line)
        cleaned.append(kept)
    return cleaned


def _width(line: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in line)


def _join_wrapped(pages: list[list[str]]) -> list[Line]:
    """把排版造成的換行接回去。

    只有「上一行幾乎寫滿、沒有句末標點、下一行也不是標題或條列」才接。
    """
    widths = sorted(_width(s) for lines in pages for s in lines)
    full = widths[int(len(widths) * 0.9)] if widths else 0
    result: list[Line] = []
    previous = ""
    for number, lines in enumerate(pages, start=1):
        for line in lines:
            wrapped = (
                previous
                and _width(previous) >= full * 0.85
                and previous[-1] not in END
                and not HEADING.match(previous)
                and not (HEADING.match(line) or ITEM.match(line) or FIELD.match(line))
            )
            if wrapped:
                space = " " if previous[-1].isascii() and line[0].isascii() else ""
                page, text = result[-1]
                result[-1] = (page, text + space + line)
            else:
                result.append((number, line))
            previous = line
    return result
