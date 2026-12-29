"""產生現場展示用的新增公告 PDF（虛構公司「岳澄感測股份有限公司」）。

`samples/yuecheng/` 包含 384 份模擬企業知識庫文件（376 份 Markdown＋8 份多頁 PDF 規章）；
本腳本可重新產生 `samples/live-demo/公告_差旅日支費調整.pdf`（供現場拖曳匯入展示）。

執行：uv run python samples/make_yuecheng.py
"""

import os
import re
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT_PATH = os.getenv("FONT_PATH", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf")

LIVE = Path(__file__).parent / "live-demo"
COMPANY = "岳澄感測股份有限公司"
HEADER = f"{COMPANY}　內部文件"

LIVE_NOTICE = [
    f"{COMPANY} 人資行政部公告",
    "公告編號：ANN-2026-099",
    "公告日期：2026年12月20日",
    "生效日期：2026年12月28日",
    "主旨：修正《差旅費用辦法》第 6 條國內出差日支費標準",
    "",
    "一、說明",
    "因應近年國內餐飲與交通雜支物價調整，經總經理核定，調整國內出差日支費標準。",
    "二、修正內容",
    (
        "自生效日起，修正《差旅費用辦法》（REG-003）第 6 條："
        "國內出差日支費由每日 800 元調整為每日 1,000 元，無須檢附單據。"
    ),
    "當日往返且出差時間未滿 4 小時者，日支費減半發給，由 400 元調整為 500 元。",
    "其餘條文不變，出差住宿費仍依現行公告辦理。",
]


def _wrap(text: str, max_width: int = 66) -> list[str]:
    if not text:
        return [""]
    out, buf, w = [], [], 0
    for ch in text:
        cw = 2 if ord(ch) > 0x2E7F else 1
        if w + cw > max_width and buf:
            out.append("".join(buf))
            buf, w = [ch], cw
        else:
            buf.append(ch)
            w += cw
    if buf:
        out.append("".join(buf))
    return out


def write_pdf(path: Path, lines: list[str]) -> None:
    pdfmetrics.registerFont(TTFont("TC", FONT_PATH, subfontIndex=0))
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    margin_x, top_y, bottom_y = 56, height - 66, 56
    page = 1

    def chrome(p: int) -> None:
        c.setFont("TC", 9)
        c.drawString(margin_x, height - 34, HEADER)
        c.drawRightString(width - margin_x, 30, f"第 {p} 頁")

    chrome(page)
    y = top_y
    for i, line in enumerate(lines):
        is_title = i == 0
        is_heading = bool(re.match(r"^(第\s*[\d一二三四五六七八九十百]+\s*[章節條]|[一二三四五六七八九十]+、)", line))
        size = 15 if is_title else (11.5 if is_heading else 10.5)
        leading = 24 if is_title else (20 if is_heading else 17)
        for part in _wrap(line, 44 if is_title else 66):
            if y < bottom_y:
                c.showPage()
                page += 1
                chrome(page)
                y = top_y
            c.setFont("TC", size)
            c.drawString(margin_x, y, part)
            y -= leading
    c.save()


def main() -> None:
    write_pdf(LIVE / "公告_差旅日支費調整.pdf", LIVE_NOTICE)
    print(f"已產生現場展示公告：{LIVE / '公告_差旅日支費調整.pdf'}")


if __name__ == "__main__":
    main()
