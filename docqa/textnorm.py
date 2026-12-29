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
MEASURE = "日天年月週周元人次件小個分級版條章折倍歲份點組台臺間成％%工名位筆場期梯階職晚夜餐本冊張支瓶罐顆只隻格道"
# 「下一位、同一天、另一份」的「一」是指稱，不是數量
CN_NUMBER = re.compile(
    rf"(?<=第)[{CN}]+|(?<=百分之)[{CN}]+|(?![一](?<=[下上同另任某這那唯][一]))[{CN}]+(?=\s*[{MEASURE}])"
)
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?(?:\s*[萬億])?")
DATE = re.compile(
    r"(?:中華)?(?:民國)?\s*(?<!\d)(\d{2,4})\s*(?:年|[-/.])\s*(\d{1,2})\s*(?:月|[-/.])\s*(\d{1,2})(?!\d)\s*日?"
)
# 條號、章節、頁碼、版次、文號／料號與條列序號不是數值規定
STRUCTURAL = re.compile(
    r"第\s*[零〇一二兩三四五六七八九十百千\d]+\s*[條章節款項點頁版號]"
    r"|\b(?:v|version\s*)?\d+\.\d+(?:\.\d+)*\s*版?"
    r"|\d{4}\s*年\s*版",
    re.I,
)
CODE_ID = re.compile(r"\b[A-Za-z]{1,6}(?:-[A-Za-z0-9]+)+\b")
LIST_PREFIX = re.compile(
    r"(?:^|(?<=[。；：\n]))\s*(?:[（(][零〇一二兩三四五六七八九十\d]+[）)]|[零〇一二兩三四五六七八九十\d]+\s*[、.．](?!\d))"
)
UNIT_TOKEN = re.compile(
    r"^\s*(?:個\s*)?(工作日|工作天|小時|分鐘|秒鐘|個月|星期|禮拜|天|日|號|年|月|週|周|分|秒"
    r"|元|塊|圓|人|名|位|次|回|件|個|顆|只|隻|支|瓶|罐|台|臺|張|份|本|冊|筆|組|道|格|間|晚|夜|餐|折|倍|歲|成|%|％"
    r"|[A-Za-z°℃℉Ωμ]+(?:/[A-Za-z]+)?)"
)
UNIT_ALIAS = {
    "天": "日",
    "工作日": "日",
    "工作天": "日",
    "個月": "月",
    "周": "週",
    "星期": "週",
    "禮拜": "週",
    "分鐘": "分",
    "秒鐘": "秒",
    "塊": "元",
    "圓": "元",
    "名": "人",
    "位": "人",
    "回": "次",
    "瓶": "支",
    "罐": "支",
    "臺": "台",
    "冊": "本",
    "隻": "只",
    "％": "%",
    "hr": "小時",
    "hrs": "小時",
    "hour": "小時",
    "hours": "小時",
    "h": "小時",
    "min": "分",
    "mins": "分",
    "sec": "秒",
    "secs": "秒",
    "s": "秒",
    "nt": "元",
    "ntd": "元",
    "twd": "元",
}
TIME_TO_HOURS = {"秒": 1 / 3600, "分": 1 / 60, "小時": 1.0, "日": 24.0, "週": 168.0, "月": 720.0, "年": 8760.0}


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


def quantities(text: str) -> dict[str, set[str]]:
    """取出帶正規化單位的數值與日期（排除條號、料號與條列編號），供矛盾比對使用。"""
    cleaned = CODE_ID.sub(" ", STRUCTURAL.sub(" ", unicodedata.normalize("NFKC", text)))
    cleaned = LIST_PREFIX.sub(" ", cleaned)
    cleaned = CN_NUMBER.sub(lambda m: str(chinese_to_int(m.group())), cleaned)
    found: dict[str, set[str]] = {}

    def take_date(match: re.Match) -> str:
        value = to_date(*match.groups())
        if not value:
            return match.group()
        found.setdefault("date", set()).add(value.isoformat())
        return " "

    cleaned = DATE.sub(take_date, cleaned)
    for match in NUMBER.finditer(cleaned):
        raw = match.group().replace(",", "").replace(" ", "")
        scale = BIG.get(raw[-1], 1)
        value = float(raw.rstrip("萬億")) * scale
        formatted = f"{value:g}" if value < 1e15 else str(int(value))
        before = cleaned[: match.start()].rstrip()
        after = UNIT_TOKEN.match(cleaned[match.end() :])
        if before.endswith("百分之"):
            unit = "%"
        elif after:
            token = after.group(1)
            key = token.lower() if token.isascii() else token
            unit = UNIT_ALIAS.get(key, key)
            # 「每月 10 日及 25 日」是幾號（發薪／撥款日），不是持續天數
            if unit == "日" and re.search(r"(?:每月|次月|當月)[^。；，]{0,12}$", before):
                unit = "號"
        elif re.search(r"(?:新臺幣|新台幣|NT\$?)$", before, re.I):
            unit = "元"
        else:
            unit = ""
        found.setdefault(unit, set()).add(formatted)
    return found


def safe_tag(text: str) -> str:
    """文件裡若出現角括號，換成全形，避免假冒 <資料> 標籤。"""
    return text.replace("<", "＜").replace(">", "＞")
