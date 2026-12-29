import pytest

from docqa import calculator, config, llm, verify
from docqa.ingest import ingest
from docqa.pipeline import answer_question
from eval import run_eval


def test_safe_eval_arithmetic_and_parentheses():
    assert calculator.safe_eval("1200000 * 0.0005 * 45") == pytest.approx(27000.0)
    assert calculator.safe_eval("(1000000 - 400000) * 0.15") == pytest.approx(90000.0)
    assert calculator.safe_eval("-10 + +25 / 5") == pytest.approx(-5.0)


@pytest.mark.parametrize(
    "bad_expr",
    [
        "",
        "   ",
        "__import__('os').system('ls')",
        "abs(-5)",
        "x + 1",
        "(1).__class__",
        "True + 1",
        "2 ** 100",
        "10 / 0",
        "10 // 3",
        "10 % 3",
        "1e20 * 2",
        "1 +",
    ],
)
def test_safe_eval_rejects_unsafe_or_invalid_expressions(bad_expr):
    with pytest.raises(ValueError):
        calculator.safe_eval(bad_expr)


def test_needs_calculation_precision():
    assert calculator.needs_calculation("120 萬元貨款晚了 45 天，可以收多少違約金")
    assert calculator.needs_calculation("客戶有 120 萬元貨款晚了 45 天才付，可以收多少違約金？請附上合約條文依據。")
    assert calculator.needs_calculation("訂單總額 100 萬元，已出貨 40 萬元，提前解約一共要付多少違約金？")
    assert calculator.needs_calculation("出差 3 晚合計可報多少？")
    assert calculator.needs_calculation("出差自己開車跑了 200 公里，依公司規定可以報多少元油錢補貼？")

    assert not calculator.needs_calculation("去台北出差住宿每晚最多報多少")
    assert not calculator.needs_calculation("下週去台北出差住兩晚，飯店一晚最多可以報多少？")
    assert not calculator.needs_calculation("研發部要買一台 50 萬元的伺服器，要經過哪些人簽核？")
    assert not calculator.needs_calculation("50 萬伺服器要誰簽")
    assert not calculator.needs_calculation("2026 年 9 月研發部的差旅費是多少？")
    assert not calculator.needs_calculation("台中倉現在還有多少個 YC-TH-210？")
    assert not calculator.needs_calculation("請問逾期違約金怎麼計算？")


def test_grounded_numbers_supports_chinese_units_and_ratios():
    q_nums = calculator.grounded_numbers("客戶有 120 萬元貨款晚了 45 天才付")
    assert 1200000.0 in q_nums and 45.0 in q_nums

    assert 1200000.0 in calculator.grounded_numbers("未付金額一百二十萬元")
    assert 0.0005 in calculator.grounded_numbers("每逾一日按未付金額萬分之五加計違約金")
    assert 0.003 in calculator.grounded_numbers("手續費為千分之三")
    assert 0.05 in calculator.grounded_numbers("違約金為百分之五")
    assert 0.05 in calculator.grounded_numbers("手續費 5%")
    assert 0.15 in calculator.grounded_numbers("違約金 15%")


def test_compute_rejects_fabricated_rate_and_hidden_constants(monkeypatch):
    passages = [
        {
            "n": 1,
            "title": "標準銷售合約範本",
            "filename": "sales.md",
            "context": "《標準銷售合約範本》｜第 5 條",
            "text": "甲方逾期付款者，每逾一日，按未付金額萬分之五加計違約金，至付清之日止。",
            "role": "retrieved",
        }
    ]
    question = "客戶有 120 萬元貨款晚了 45 天才付，可以收多少違約金？"

    # 1. 模型捏造費率 0.01（原文為萬分之五 0.0005）必須遭拒絕
    def forged_rate_chat(system, user, schema):
        return {
            "calculable": True,
            "calculations": [
                {
                    "label": "逾期付款違約金試算",
                    "expression": "1200000 * 0.01 * 45",
                    "unit": "元",
                    "source_n": 1,
                    "basis_quote": "每逾一日按未付金額萬分之五加計違約金",
                    "inputs": [
                        {"name": "未付金額", "value": 1200000, "from": "question"},
                        {"name": "日違約金率", "value": 0.01, "from": "source"},
                        {"name": "逾期天數", "value": 45, "from": "question"},
                    ],
                }
            ],
        }, {"input": 5, "output": 5}

    monkeypatch.setattr(llm, "chat_json", forged_rate_chat)
    calcs, _ = calculator.compute(question, passages, [1])
    assert calcs == []

    # 2. 模型在 expression 偷渡未列於 inputs 的捏造常數也必須遭拒絕
    def hidden_constant_chat(system, user, schema):
        return {
            "calculable": True,
            "calculations": [
                {
                    "label": "逾期付款違約金試算",
                    "expression": "1200000 * 0.0005 * 45 * 2",
                    "unit": "元",
                    "source_n": 1,
                    "basis_quote": "每逾一日按未付金額萬分之五加計違約金",
                    "inputs": [
                        {"name": "未付金額", "value": 1200000, "from": "question"},
                        {"name": "日違約金率", "value": 0.0005, "from": "source"},
                        {"name": "逾期天數", "value": 45, "from": "question"},
                    ],
                }
            ],
        }, {"input": 5, "output": 5}

    monkeypatch.setattr(llm, "chat_json", hidden_constant_chat)
    calcs2, _ = calculator.compute(question, passages, [1])
    assert calcs2 == []


def test_end_to_end_penalty_calculation_keeps_verify_strict(app_env, monkeypatch):
    contract = (
        "標準銷售合約範本\n"
        "文件編號：LEG-001\n"
        "生效日期：2026-04-01\n"
        "第 5 條 付款條件與逾期違約金\n"
        "2. 甲方逾期付款者，每逾一日，按未付金額萬分之五加計違約金，至付清之日止。\n"
    )
    ingest("sales-contract-template.md", contract.encode("utf-8"))

    question = "客戶有 120 萬元貨款晚了 45 天才付，可以收多少違約金？請附上合約條文依據。"

    def dual_chat(system, user, schema):
        app_env["prompts"].append(user)
        if "calculations" in schema["properties"]:
            return {
                "calculable": True,
                "calculations": [
                    {
                        "label": "逾期付款違約金試算",
                        "expression": "1200000 * 0.0005 * 45",
                        "unit": "元",
                        "source_n": 1,
                        "basis_quote": "每逾一日，按未付金額萬分之五加計違約金",
                        "inputs": [
                            {"name": "未付金額", "value": 1200000, "from": "question"},
                            {"name": "日違約金率", "value": 0.0005, "from": "source"},
                            {"name": "逾期天數", "value": 45, "from": "question"},
                        ],
                    }
                ],
            }, {"input": 12, "output": 8}
        return {
            "answerable": True,
            "missing": "",
            "direct_answer": "",
            "sentences": [
                {
                    "text": "依《標準銷售合約範本》（LEG-001）第 5 條第 2 款，每逾一日按未付金額萬分之五加計違約金。",
                    "sources": [1],
                },
                {"text": "逾期 45 天違約金合計 27,000 元。", "sources": [1]},
            ],
        }, {"input": 10, "output": 5}

    monkeypatch.setattr(llm, "chat_json", dual_chat)
    result = answer_question(question)

    assert result["status"] == "grounded"
    # verify.py 仍嚴格攔截衍生算術句裡的 27000
    assert result["sentences"][0]["unsupported"] == []
    assert result["sentences"][1]["unsupported"] == ["27000"]

    # 獨立計算機通道提供確定性 27,000 元結果
    assert len(result["calculations"]) == 1
    calc = result["calculations"][0]
    assert calc["result"] == pytest.approx(27000.0)
    assert calc["formatted"] == "27,000 元"
    assert calc["verified"] is True
    assert calc["source_n"] == 1
    assert any("萬分之五" in m for m in result["sources"][0]["marks"])

    # eval/run_eval.py 可正確透過 visible 與 judge 驗證 Q19
    assert "27000元" in run_eval.plain(run_eval.visible(result))
    q19 = {
        "id": "Q19",
        "expected_status": "grounded",
        "must_include": ["27,000|27000|2萬7千|二萬七千", "萬分之五|0.05%|0.0005"],
        "must_not_include": [],
        "expected_sources": ["sales-contract-template.md"],
    }
    assert run_eval.judge(q19, result) == []


def test_calculator_skipped_when_disabled_or_pure_rag(app_env, monkeypatch):
    ingest(
        "sales-contract-template.md",
        "標準銷售合約範本\n生效日期：2026-04-01\n第 5 條\n每逾一日按未付金額萬分之五加計違約金。\n".encode(),
    )
    app_env["reply"] = {
        "answerable": True,
        "missing": "",
        "sentences": [{"text": "每逾一日按未付金額萬分之五加計違約金。", "sources": [1]}],
    }
    question = "120 萬元貨款晚了 45 天，可以收多少違約金？"

    monkeypatch.setattr(config, "CALCULATOR_ENABLED", False)
    res_disabled = answer_question(question)
    assert res_disabled["calculations"] == []
    assert len(app_env["prompts"]) == 1

    app_env["prompts"].clear()
    monkeypatch.setattr(config, "CALCULATOR_ENABLED", True)
    monkeypatch.setattr(config, "PURE_RAG", True, raising=False)
    res_pure = answer_question(question)
    assert res_pure["calculations"] == []
    assert len(app_env["prompts"]) == 1


def test_verify_module_still_rejects_derived_numbers():
    passages = [{"n": 1, "context": "《標準銷售合約》", "text": "每逾一日按未付金額萬分之五加計違約金。"}]
    (checked,) = verify.check(
        [{"text": "違約金為 27,000 元。", "sources": [1]}],
        passages,
        "120 萬元貨款晚了 45 天，可以收多少違約金？",
    )
    assert checked["unsupported"] == ["27000"]
