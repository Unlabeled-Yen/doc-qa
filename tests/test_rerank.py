import math

import httpx
import pytest

from docqa import config, rerank
from docqa.ingest import ingest
from docqa.pipeline import answer_question


def _make_candidates(count: int) -> tuple[list[dict], list[dict]]:
    chunks = [{"heading": f"第{i + 1}條", "text": f"段落內容 {i + 1}"} for i in range(count)]
    candidates = [
        {
            "index": i,
            "rrf": round(0.032 - i * 0.002, 4),
            "vector_rank": i + 1,
            "vector_score": round(0.85 - i * 0.04, 3),
            "bm25_rank": i + 1 if i % 2 == 0 else None,
            "bm25_score": 1.5 if i % 2 == 0 else 0.0,
        }
        for i in range(count)
    ]
    return candidates, chunks


def test_rerank_reorders_rank5_to_rank1_and_preserves_fields(monkeypatch):
    candidates, chunks = _make_candidates(6)
    monkeypatch.setattr(config, "RERANK_ENABLED", True)
    monkeypatch.setattr(rerank, "is_available", lambda: True)
    # 粗排第 5 名（index=4）獲得最高精排分數 0.95324；並測試同分時依原 RRF 順序穩定排序
    monkeypatch.setattr(rerank, "score_pairs", lambda q, texts: [0.42, 0.60, 0.60, 0.35, 0.95324, 0.12])

    selected, meta = rerank.rerank("查詢問題", candidates, chunks, top_k=4)

    assert meta == {
        "enabled": True,
        "applied": True,
        "model": config.RERANK_MODEL,
        "candidates": 6,
        "selected": 4,
        "fallback_reason": "",
    }
    assert [s["index"] for s in selected] == [4, 1, 2, 0]
    assert selected[0]["rerank_rank"] == 1
    assert selected[0]["rerank_score"] == 0.9532
    assert selected[1]["rerank_rank"] == 2
    assert selected[2]["rerank_rank"] == 3
    # 保留既有 RRF 與向量／BM25 欄位
    assert selected[0]["vector_rank"] == 5
    assert selected[0]["bm25_rank"] == 5
    assert selected[0]["rrf"] == candidates[4]["rrf"]


def test_rerank_graceful_degradation_disabled_and_pure_rag(monkeypatch):
    candidates, chunks = _make_candidates(5)
    monkeypatch.setattr(rerank, "is_available", lambda: True)

    selected_disabled, meta_disabled = rerank.rerank("問題", candidates, chunks, top_k=3, enabled=False)
    assert [s["index"] for s in selected_disabled] == [0, 1, 2]
    assert meta_disabled["applied"] is False
    assert meta_disabled["fallback_reason"] == "disabled"
    assert "rerank_rank" not in selected_disabled[0]

    monkeypatch.setattr(config, "RERANK_ENABLED", False)
    selected_cfg, meta_cfg = rerank.rerank("問題", candidates, chunks, top_k=3)
    assert [s["index"] for s in selected_cfg] == [0, 1, 2]
    assert meta_cfg["applied"] is False
    assert meta_cfg["fallback_reason"] == "disabled"

    monkeypatch.setattr(config, "RERANK_ENABLED", True)
    monkeypatch.setattr(config, "PURE_RAG", True, raising=False)
    selected_pure, meta_pure = rerank.rerank("問題", candidates, chunks, top_k=3)
    assert [s["index"] for s in selected_pure] == [0, 1, 2]
    assert meta_pure["applied"] is False
    assert meta_pure["fallback_reason"] == "pure_rag"


def test_rerank_graceful_degradation_unavailable_and_scoring_failure(monkeypatch):
    candidates, chunks = _make_candidates(5)
    monkeypatch.setattr(config, "RERANK_ENABLED", True)

    monkeypatch.setattr(rerank, "is_available", lambda: False)
    selected_unavail, meta_unavail = rerank.rerank("問題", candidates, chunks, top_k=3)
    assert [s["index"] for s in selected_unavail] == [0, 1, 2]
    assert meta_unavail["applied"] is False
    assert meta_unavail["fallback_reason"] == "model_unavailable"

    monkeypatch.setattr(rerank, "is_available", lambda: True)
    monkeypatch.setattr(rerank, "score_pairs", lambda q, texts: None)
    selected_err, meta_err = rerank.rerank("問題", candidates, chunks, top_k=3)
    assert [s["index"] for s in selected_err] == [0, 1, 2]
    assert meta_err["applied"] is False
    assert meta_err["fallback_reason"] == "scoring_failed"


def test_is_available_caches_and_handles_connection_errors(monkeypatch):
    rerank.reset_cache()
    calls = 0

    class FakeResp:
        def __init__(self, models):
            self._models = models

        def raise_for_status(self):
            return None

        def json(self):
            return {"models": [{"name": m} for m in self._models]}

    def fake_get_ok(url, timeout=2.5):
        nonlocal calls
        calls += 1
        return FakeResp([config.RERANK_MODEL, "qwen3.5:4b"])

    monkeypatch.setattr(httpx, "get", fake_get_ok)
    assert rerank.is_available() is True
    assert rerank.is_available() is True
    assert calls == 1  # 快取命中不重打 /api/tags

    rerank.reset_cache()

    def fake_get_fail(url, timeout=2.5):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", fake_get_fail)
    assert rerank.is_available() is False


def test_score_pairs_qwen3_logprobs_and_structured_fallback(monkeypatch):
    captured = []

    class FakePostResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_post_logprobs(url, json, timeout):
        captured.append(json)
        if "相關段落" in json["prompt"]:
            return FakePostResp(
                {
                    "response": "yes",
                    "logprobs": [
                        {
                            "token": "yes",
                            "logprob": -0.1,
                            "top_logprobs": [
                                {"token": "yes", "logprob": -0.1},
                                {"token": "no", "logprob": -2.4},
                            ],
                        }
                    ],
                }
            )
        return FakePostResp(
            {
                "response": "no",
                "logprobs": [
                    {
                        "token": "no",
                        "logprob": -0.2,
                        "top_logprobs": [
                            {"token": "no", "logprob": -0.2},
                            {"token": "yes", "logprob": -3.0},
                        ],
                    }
                ],
            }
        )

    monkeypatch.setattr(httpx, "post", fake_post_logprobs)
    scores = rerank.score_pairs("測試查詢", ["這是相關段落", "這是無關段落"])
    assert scores is not None and len(scores) == 2
    expected_hi = math.exp(-0.1) / (math.exp(-0.1) + math.exp(-2.4))
    expected_lo = math.exp(-3.0) / (math.exp(-3.0) + math.exp(-0.2))
    assert scores[0] == pytest.approx(expected_hi, abs=1e-6)
    assert scores[1] == pytest.approx(expected_lo, abs=1e-6)
    assert captured[0]["raw"] is True
    assert captured[0]["logprobs"] is True
    assert "<Query>: 測試查詢" in captured[0]["prompt"]

    # 無 logprobs 時回退至 0–10 結構化分數正規化
    def fake_post_no_logprobs(url, json, timeout):
        if json.get("format"):
            return FakePostResp({"response": '{"score": 8.5}'})
        return FakePostResp({"response": "yes"})

    monkeypatch.setattr(httpx, "post", fake_post_no_logprobs)
    fallback_scores = rerank.score_pairs("測試查詢", ["段落A"])
    assert fallback_scores == [0.85]

    # 連線或逾時異常時回傳 None
    def fake_post_timeout(url, json, timeout):
        raise httpx.TimeoutException("timed out")

    monkeypatch.setattr(httpx, "post", fake_post_timeout)
    assert rerank.score_pairs("測試查詢", ["段落A"]) is None


def test_pipeline_integration_with_and_without_rerank(app_env, monkeypatch):
    # 先放入一份已廢止文件，確認 active_chunks 索引對齊不偏移
    ingest("void_doc.txt", "舊手冊\n狀態：廢止\n第一條 測試\n已廢止的規定 999 元。\n".encode())
    ingest("doc1.txt", "辦公規範\n生效日期：2026-01-01\n第一條 門禁\n員工需配戴識別證進入。\n".encode())
    ingest("doc2.txt", "出差辦法\n生效日期：2026-01-01\n第二條 交通\n高鐵實報實銷，須檢附票根。\n".encode())
    ingest("doc3.txt", "補貼辦法\n生效日期：2026-01-01\n第三條 餐費\n加班誤餐費每餐補助 150 元。\n".encode())

    # 1. 啟用精排：故意給 doc3（加班誤餐費 150 元）最高精排分數，驗證重排至首位並寫入 trace / rank
    monkeypatch.setattr(config, "RERANK_ENABLED", True)
    monkeypatch.setattr(rerank, "is_available", lambda: True)
    monkeypatch.setattr(
        rerank,
        "score_pairs",
        lambda q, texts: [0.98 if "150 元" in t else 0.2 for t in texts],
    )
    app_env["reply"] = {
        "answerable": True,
        "missing": "",
        "sentences": [{"text": "加班誤餐費每餐補助 150 元。", "sources": [1]}],
    }
    res_on = answer_question("加班誤餐費補助多少？")
    assert res_on["status"] == "grounded"
    assert res_on["sources"][0]["rank"]["rerank_rank"] == 1
    assert res_on["sources"][0]["rank"]["rerank_score"] == 0.98
    assert "150 元" in res_on["sources"][0]["text"]
    assert res_on["trace"]["rerank"].startswith("精排（")
    assert "rerank" in res_on["timing"]

    # 2. 停用精排（RERANK_ENABLED=False）：優雅降級且不中斷問答流程
    monkeypatch.setattr(config, "RERANK_ENABLED", False)
    app_env["reply"] = {
        "answerable": True,
        "missing": "",
        "sentences": [{"text": "加班誤餐費每餐補助 150 元。", "sources": [3]}],
    }
    res_off = answer_question("加班誤餐費補助多少？")
    assert "精排略過" in res_off["trace"]["rerank"]
    assert all("rerank_rank" not in (s.get("rank") or {}) for s in res_off["sources"])


def test_sub_question_balanced_rerank(monkeypatch):
    monkeypatch.setattr(config, "PURE_RAG", False)
    monkeypatch.setattr(config, "RERANK_ENABLED", True)
    monkeypatch.setattr(rerank, "is_available", lambda: True)

    chunks = [
        {"heading": "報修", "text": "緊急報修請撥資訊部分機 168。"},
        {"heading": "報修補充", "text": "一般報修請上岳澄服務台開單。"},
        {"heading": "備機", "text": "備用筆電最長可借用 14 天。"},
        {"heading": "其他", "text": "一般行政聯絡窗口。"},
    ]
    candidates = [{"index": i, "rrf": 0.03 - i * 0.001, "vector_rank": i + 1, "vector_score": 0.8} for i in range(4)]

    def fake_score(q, texts):
        if "借" in q:
            return [0.1, 0.1, 0.96, 0.05]
        return [0.95, 0.90, 0.12, 0.05]

    monkeypatch.setattr(rerank, "score_pairs", fake_score)
    selected, meta = rerank.rerank(
        "電腦壞了找誰？有電腦可以借嗎？",
        candidates,
        chunks,
        top_k=2,
        enabled=True,
        sub_queries=["電腦壞了找誰", "有電腦可以借嗎"],
    )
    assert meta["applied"] is True
    # 兩子題各取首位：index 0（分機 168）與 index 2（借用 14 天）不會被子題 1 的次佳段（index 1）擠掉
    assert [s["index"] for s in selected] == [0, 2]
    assert [s["rerank_rank"] for s in selected] == [1, 2]
