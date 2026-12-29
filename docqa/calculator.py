"""獨立計算機工具（Calculator Tool）：確定性 Python AST 算術試算與運算元溯源檢查。

為什麼獨立：嚴格維持 docqa/verify.py「原文零衍生數字」的防線完全不動，
改由本模組從問題與引用原文抽取結構化運算元，並於程式端驗證每個常數皆有真實出處，
再透過 Python ast 白名單四則運算器產出確定性試算結果。
"""

import ast
import logging
import math
import operator
import re
import unicodedata

from . import llm
from .textnorm import CODE_ID, DATE, DIGITS, STRUCTURAL, chinese_to_int, facts, safe_tag

MAX_EXPRESSION_LEN = 200
MAX_MAGNITUDE = 1e15

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

# 去除日曆年月（如「2026 年 9 月」），保留數量詞（「3 個月」「2 年」「45 天」）
_CALENDAR_YEAR = re.compile(r"(?:19|20)\d{2}\s*年")
_CALENDAR_MONTH_DAY = re.compile(r"(?<!個)(?<!\d)(?:1[0-2]|0?[1-9])\s*月(?:\s*(?:[12]?\d|3[01])\s*[日號])?")
_HAS_VALUE = re.compile(
    r"(?:\d+(?:,\d{3})*(?:\.\d+)?|[一二兩三四五六七八九十百千萬億]+)\s*"
    r"(?:萬|億|元|塊|圓|天|日|晚|夜|小時|分鐘|個?工作[天日]|個?月|週|周|年|件|台|臺|個|張|筆|組|次|公里|%|％|折|成)"
    r"|\d+(?:\.\d+)?\s*[+\-*/×÷]\s*\d+(?:\.\d+)?"
)
_CALC_INTENT = re.compile(
    r"多少違約金|可收多少|可以收多少|能收多少|應收多少|要付多少|需付多少|應付多少|"
    r"可以報多少|可報多少|能報多少|報多少元|可領多少|可以領多少|能領多少|補貼多少|補助多少|"
    r"多少賠償|賠償多少|一共|合計|總計|總共|共計|試算|計算|折算|共需|共可|共要"
)
# 單價／單晚／單日上限查詢（如「飯店一晚最多可以報多少？」）屬於查規定而非總額算術計算
_UNIT_CAP_QUERY = re.compile(r"(?:每|一)\s*[晚天日次月年小時公里件個]\s*(?:最多|上限|最高|可報|可以報|能報)")

_RATIO_PATTERNS: list[tuple[re.Pattern[str], float, bool]] = [
    (re.compile(r"萬分之\s*([零〇一二兩三四五六七八九十百千萬億點\d.]+)"), 10_000.0, False),
    (re.compile(r"千分之\s*([零〇一二兩三四五六七八九十百千萬億點\d.]+)"), 1_000.0, False),
    (re.compile(r"百分之\s*([零〇一二兩三四五六七八九十百千萬億點\d.]+)"), 100.0, True),
    (re.compile(r"(\d+(?:\.\d+)?|[零〇一二兩三四五六七八九十百千萬億點]+)\s*[%％]"), 100.0, True),
    (re.compile(r"(\d+(?:\.\d+)?)\s*‰"), 1_000.0, True),
    (re.compile(r"(\d+(?:\.\d+)?)\s*‱"), 10_000.0, True),
]
_ARABIC_BIG_NUM = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*([萬億])")
_CN_BIG_NUM = re.compile(r"[一二兩三四五六七八九十百千]+[萬億]")
_BIG_UNIT = {"萬": 10_000.0, "億": 100_000_000.0}

PROMPT = """你是精確計算公式抽取器。請根據 <資料> 裡的規定與使用者問題中的已知數值，判斷能否列出明確的算術計算式。

規則：
1. 只能從 <資料> 與問題提取數值，絕對不可自行編造費率、門檻或金額；不要自己心算最終答案，只要寫出算式 expression。
2. 算式 expression 只能包含數字、空白、小數點、括號 () 與四則運算符號 + - * /（不可含單位、逗號、% 符號或函數）。
3. 百分比或比例請直接換算為小數寫入 expression 與 inputs（如 15%→0.15、萬分之五→0.0005、千分之三→0.003）；
   「120 萬元」寫成 1200000。
4. inputs 必須列出 expression 中用到的每一個數值，並正確標示其來源 from：
   - 來自使用者問題的數值填 "question"
   - 來自 <資料 編號=N> 原文的數值填 "source"，且 source_n 必須填該段編號 N。
5. basis_quote 請摘錄原文中定義該計算規則或費率的關鍵短句。
6. 若資料不足或問題不需要算術計算，calculable 填 false，calculations 填 []。"""

SCHEMA = {
    "type": "object",
    "properties": {
        "calculable": {"type": "boolean"},
        "calculations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "expression": {"type": "string"},
                    "unit": {"type": "string"},
                    "source_n": {"type": "integer"},
                    "basis_quote": {"type": "string"},
                    "inputs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "value": {"type": "number"},
                                "from": {"type": "string", "enum": ["question", "source"]},
                            },
                            "required": ["name", "value", "from"],
                        },
                    },
                },
                "required": ["label", "expression", "unit", "source_n", "basis_quote", "inputs"],
            },
        },
    },
    "required": ["calculable", "calculations"],
}


def needs_calculation(question: str) -> bool:
    """判斷問題是否同時具備「具體輸入數值」與「明確計算意圖」，並排除單價上限查詢。"""
    cleaned = unicodedata.normalize("NFKC", question)
    if _UNIT_CAP_QUERY.search(cleaned):
        return False
    cleaned = CODE_ID.sub(" ", STRUCTURAL.sub(" ", cleaned))
    cleaned = DATE.sub(" ", cleaned)
    cleaned = _CALENDAR_YEAR.sub(" ", cleaned)
    cleaned = _CALENDAR_MONTH_DAY.sub(" ", cleaned)
    return bool(_HAS_VALUE.search(cleaned)) and bool(_CALC_INTENT.search(cleaned))


def _eval_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant):
        val = node.value
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError("僅允許整數或浮點數常數")
        fval = float(val)
        if not math.isfinite(fval) or abs(fval) > MAX_MAGNITUDE:
            raise ValueError("數值超出安全範圍")
        return fval
    if isinstance(node, ast.UnaryOp):
        op = _UNARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError(f"不允許的一元運算：{type(node.op).__name__}")
        return float(op(_eval_ast(node.operand)))
    if isinstance(node, ast.BinOp):
        op = _BIN_OPS.get(type(node.op))
        if op is None:
            raise ValueError(f"不允許的運算子：{type(node.op).__name__}")
        left = _eval_ast(node.left)
        right = _eval_ast(node.right)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ValueError("不可除以零")
        res = float(op(left, right))
        if not math.isfinite(res) or abs(res) > MAX_MAGNITUDE:
            raise ValueError("計算結果超出安全範圍")
        return res
    raise ValueError(f"不允許的語法節點：{type(node).__name__}")


def safe_eval(expression: str) -> float:
    """使用 Python AST 白名單執行確定性四則運算，拒絕任何非算術語法。"""
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("算式不可為空")
    expr = expression.strip()
    if len(expr) > MAX_EXPRESSION_LEN:
        raise ValueError("算式長度超過限制")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"算式語法錯誤：{exc}") from exc
    return _eval_ast(tree)


def _extract_ast_constants(expression: str) -> list[float]:
    """取出算式 AST 內所有的數值常數，確保無隱藏未溯源常數。"""
    tree = ast.parse(expression.strip(), mode="eval")
    constants: list[float] = []

    def walk(node: ast.AST) -> None:
        if isinstance(node, ast.Expression):
            walk(node.body)
        elif (
            isinstance(node, ast.UnaryOp)
            and isinstance(node.op, ast.USub)
            and isinstance(node.operand, ast.Constant)
            and isinstance(node.operand.value, (int, float))
            and not isinstance(node.operand.value, bool)
        ):
            constants.append(-float(node.operand.value))
        elif isinstance(node, ast.UnaryOp):
            walk(node.operand)
        elif isinstance(node, ast.BinOp):
            walk(node.left)
            walk(node.right)
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool)
        ):
            constants.append(float(node.value))

    walk(tree)
    return constants


def _parse_cn_or_num(token: str) -> float | None:
    token = unicodedata.normalize("NFKC", token).strip()
    if not token:
        return None
    try:
        val = float(token)
        return val if math.isfinite(val) else None
    except ValueError:
        pass
    if "點" in token:
        int_part, frac_part = token.split("點", 1)
        base = chinese_to_int(int_part) if int_part else 0
        if base is None or not frac_part:
            return None
        frac_digits = []
        for ch in frac_part:
            if ch in DIGITS:
                frac_digits.append(str(DIGITS[ch]))
            elif ch.isdigit():
                frac_digits.append(ch)
            else:
                return None
        return float(f"{base}.{''.join(frac_digits)}")
    parsed = chinese_to_int(token)
    return float(parsed) if parsed is not None else None


def grounded_numbers(text: str) -> set[float]:
    """從文字抽取可溯源數值，支援中文單位換算（120 萬元）與中文比例（萬分之五、千分之三、5%）。"""
    cleaned = unicodedata.normalize("NFKC", text)
    found: set[float] = set()

    for pattern, denom, keep_raw in _RATIO_PATTERNS:

        def _take_ratio(match: re.Match, d: float = denom, keep: bool = keep_raw) -> str:
            val = _parse_cn_or_num(match.group(1))
            if val is None:
                return match.group(0)
            found.add(val / d)
            if keep:
                found.add(val)
            return " "

        cleaned = pattern.sub(_take_ratio, cleaned)

    def _take_arabic_big(match: re.Match) -> str:
        raw_num = match.group(1).replace(",", "")
        found.add(float(raw_num) * _BIG_UNIT[match.group(2)])
        return " "

    cleaned = _ARABIC_BIG_NUM.sub(_take_arabic_big, cleaned)

    def _take_cn_big(match: re.Match) -> str:
        val = chinese_to_int(match.group(0))
        if val is not None:
            found.add(float(val))
        return " "

    cleaned = _CN_BIG_NUM.sub(_take_cn_big, cleaned)

    for token in facts(cleaned):
        try:
            val = float(token)
        except ValueError:
            continue
        if math.isfinite(val):
            found.add(val)

    return found


def _matches_any(val: float, candidates: set[float]) -> bool:
    return any(math.isclose(val, c, rel_tol=1e-9, abs_tol=1e-12) for c in candidates)


def _format_result(value: float, unit: str) -> str:
    rounded = round(value, 6)
    if abs(rounded - round(rounded)) < 1e-9:
        num_str = f"{int(round(rounded)):,}"
    else:
        num_str = f"{rounded:,.6f}".rstrip("0").rstrip(".")
    unit = unit.strip()
    return f"{num_str} {unit}" if unit else num_str


def _select_passages(passages: list[dict], cited_sources: list[int] | None, limit: int = 6) -> list[dict]:
    active = [p for p in passages if p.get("role") != "old_version"]
    if not cited_sources:
        return active[:limit]
    cited_set = set(cited_sources)
    prioritized = [p for p in active if p["n"] in cited_set]
    rest = [p for p in active if p["n"] not in cited_set]
    return (prioritized + rest)[:limit]


def _validate_item(
    item: dict,
    question_nums: set[float],
    by_n: dict[int, dict],
    source_cache: dict[int, set[float]],
) -> dict | None:
    if not isinstance(item, dict):
        return None
    expression = str(item.get("expression", "")).strip()
    if not expression:
        return None

    source_n = item.get("source_n")
    if isinstance(source_n, bool) or not isinstance(source_n, int) or source_n not in by_n:
        return None

    raw_inputs = item.get("inputs")
    if not isinstance(raw_inputs, list) or not raw_inputs:
        return None

    if source_n not in source_cache:
        passage = by_n[source_n]
        source_cache[source_n] = grounded_numbers(f"{passage.get('context', '')}\n{passage.get('text', '')}")
    src_nums = source_cache[source_n]

    verified_inputs: list[dict] = []
    verified_values: set[float] = set()
    for inp in raw_inputs:
        if not isinstance(inp, dict):
            return None
        origin = inp.get("from")
        val = inp.get("value")
        if origin not in ("question", "source"):
            return None
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return None
        fval = float(val)
        if not math.isfinite(fval):
            return None
        pool = question_nums if origin == "question" else src_nums
        if not _matches_any(fval, pool):
            return None
        verified_inputs.append({"name": str(inp.get("name", "")).strip() or "參數", "value": fval, "from": origin})
        verified_values.add(fval)

    try:
        result = safe_eval(expression)
        constants = _extract_ast_constants(expression)
    except ValueError:
        return None

    if not constants or not all(_matches_any(c, verified_values) for c in constants):
        return None

    passage = by_n[source_n]
    unit = str(item.get("unit", "")).strip()
    return {
        "label": str(item.get("label", "")).strip() or "程式試算結果",
        "expression": expression,
        "result": result,
        "formatted": _format_result(result, unit),
        "unit": unit,
        "source_n": source_n,
        "source_title": passage.get("title") or passage.get("filename") or "",
        "basis_quote": str(item.get("basis_quote", "")).strip(),
        "inputs": verified_inputs,
        "verified": True,
    }


def compute(question: str, passages: list[dict], cited_sources: list[int] | None = None) -> tuple[list[dict], dict]:
    """若題目需要試算，呼叫模型抽取結構化算式並做運算元溯源與 Python AST 確定性計算。"""
    zero_tokens = {"input": 0, "output": 0}
    if not passages or not needs_calculation(question):
        return [], zero_tokens

    selected = _select_passages(passages, cited_sources)
    if not selected:
        return [], zero_tokens

    blocks = [
        f"<資料 編號={p['n']}>\n出處：{safe_tag(p['context'])}\n{safe_tag(p['text'])}\n</資料>"
        for p in selected
    ]
    user_prompt = "\n".join(blocks) + f"\n\n問題：{question}"

    try:
        raw, tokens = llm.chat_json(PROMPT, user_prompt, SCHEMA)
    except llm.LLMError:
        logging.warning("計算機工具呼叫模型失敗，已略過試算")
        return [], zero_tokens

    if not isinstance(raw, dict):
        return [], tokens

    if isinstance(raw.get("calculations"), list):
        if raw.get("calculable") is False:
            return [], tokens
        candidates = raw["calculations"]
    elif "expression" in raw:
        candidates = [raw]
    else:
        return [], tokens

    question_nums = grounded_numbers(question)
    by_n = {p["n"]: p for p in passages if p.get("role") != "old_version"}
    source_cache: dict[int, set[float]] = {}

    verified: list[dict] = []
    for item in candidates:
        validated = _validate_item(item, question_nums, by_n, source_cache)
        if validated is not None:
            verified.append(validated)

    return verified, tokens
