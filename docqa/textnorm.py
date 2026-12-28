"""文字正規化：把「三日」「3 天」「中華民國115年」這類寫法變成可比較的值。

為什麼：引用檢查、版本比較都要用程式比對數字與日期，不能被寫法差異騙過。
"""

import re
import unicodedata
from datetime import date

DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
UNITS = {"十": 10, "百": 100, "千": 1000}
BIG = {"萬": 10_000, "億": 100_000_000}
CN = "零〇一二兩三四五六七八九十百千萬億"
# 中文數字只有接著量詞或跟在「第、百分之」後才算數字，避免把「統一」「一般」當成 1
MEASURE = "日天年月週周元人次件小個分級版條章折倍歲份點組台間成％%工名位筆場期梯階職晚夜餐"
# 「下一位、同一天、另一份」的「一」是指稱，不是數量
CN_NUMBER = re.compile(
    rf"(?<=第)[{CN}]+|(?<=百分之)[{CN}]+|(?![一](?<=[下上同另任某這那唯][一]))[{CN}]+(?=\s*[{MEASURE}])"
)
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?(?:\s*[萬億])?")
DATE = re.compile(
    r"(?:中華)?(?:民國)?\s*(?<!\d)(\d{2,4})\s*(?:年|[-/.])\s*(\d{1,2})\s*(?:月|[-/.])\s*(\d{1,2})(?!\d)\s*日?"
)


def chinese_to_int(text: str) -> int | None:
    text = unicodedata.normalize("NFKC", text).strip()
    if text.isdigit():
        return int(text)
    total = section = digit = 0
    for char in text:
        if char in DIGITS:
            digit = digit * 10 + DIGITS[char] if digit else DIGITS[char]
        elif char in UNITS:
            section += (digit or 1) * UNITS[char]
            digit = 0
        elif char in BIG:
            total += (section + digit or 1) * BIG[char]
            section = digit = 0
        else:
            return None
    return total + section + digit


def to_date(year: str, month: str, day: str) -> date | None:
    y = int(year)
    if y < 1911:  # 民國年
        y += 1911
    try:
        return date(y, int(month), int(day))
    except ValueError:
        return None


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return CN_NUMBER.sub(lambda m: str(chinese_to_int(m.group())), text)


def facts(text: str) -> set[str]:
    """取出一段文字中的日期與數值。"""
    text = normalize(text)
    found: set[str] = set()

    def take_date(match: re.Match) -> str:
        value = to_date(*match.groups())
        if not value:
            return match.group()
        found.add(value.isoformat())
        return " "

    text = DATE.sub(take_date, text)
    for raw in NUMBER.findall(text):
        raw = raw.replace(",", "").replace(" ", "")
        scale = BIG.get(raw[-1], 1)
        value = float(raw.rstrip("萬億")) * scale
        found.add(f"{value:g}" if value < 1e15 else str(int(value)))
    return found
