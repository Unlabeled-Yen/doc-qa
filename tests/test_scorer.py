import json

from eval import run_eval
from eval.run_eval import has, plain


def test_numbers_must_not_touch_other_digits():
    assert has("8小時", plain("時限為 8 小時"))
    assert not has("8小時", plain("時限為 168 小時"))
    assert not has("5%", plain("扣 15%"))
    assert has("2200", plain("上限 2,200 元"))
    assert has("-40", plain("溫度 -40.0°C 至 +60.0°C")) and has("60", plain("溫度 -40.0°C 至 +60.0°C"))


def test_run_saves_each_question_and_resumes(tmp_path, monkeypatch):
    calls = []
    fake_result = {
        "status": "grounded",
        "sentences": [{"text": "答案是 3 天", "sources": [1], "uncited": False, "unsupported": []}],
        "sources": [{"n": 1, "filename": "a.txt", "role": "retrieved"}],
        "notes": [],
        "conflicts": [],
        "changes": [],
        "timing": {"total": 100},
    }

    def fake_ask(question, history=None):
        calls.append(question)
        return fake_result

    monkeypatch.setattr(run_eval, "answer_question", fake_ask)
    questions = [
        {
            "id": "Q1",
            "category": "一般查詢",
            "question": "問題一",
            "expected_status": "grounded",
            "must_include": ["3"],
            "must_not_include": [],
            "expected_sources": ["a.txt"],
        },
        {
            "id": "Q2",
            "category": "一般查詢",
            "question": "問題二",
            "expected_status": "grounded",
            "must_include": ["3"],
            "must_not_include": [],
            "expected_sources": ["a.txt"],
        },
    ]
    save_path = tmp_path / "out.json"
    run_eval.run(questions[:1], save_path=save_path)
    assert len(json.loads(save_path.read_text(encoding="utf-8"))) == 1
    rows = run_eval.run(questions, save_path=save_path, resume=True)
    assert len(rows) == 2 and calls == ["問題一", "問題二"]
    assert len(json.loads(save_path.read_text(encoding="utf-8"))) == 2


def test_judge_supports_alternative_sources_and_statuses():
    item = {
        "id": "Q02",
        "expected_status": "grounded|version",
        "must_include": ["可以", "150公里|150 公里"],
        "must_not_include": [],
        "expected_sources": ["travel-expense-2026.pdf|finance-faq.md"],
    }
    result = {
        "status": "version",
        "sentences": [
            {"text": "可以，單程 150 公里以上可搭高鐵。", "sources": [1], "uncited": False, "unsupported": []}
        ],
        "sources": [{"n": 1, "filename": "finance-faq.md", "role": "retrieved"}],
        "notes": [],
        "conflicts": [],
        "changes": [],
    }
    assert run_eval.judge(item, result) == []
