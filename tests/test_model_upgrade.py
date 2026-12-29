import httpx
import pytest
from fastapi.testclient import TestClient

from docqa import __main__ as cli_main
from docqa import api, config, llm, wiki
from docqa.ingest import ingest
from docqa.pipeline import answer_question
from eval import run_eval


def test_list_ollama_models_filters_embed_and_fallback(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    monkeypatch.setattr(config, "EMBED_MODEL", "bge-m3")

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "models": [
                    {"name": "qwen3.5:4b", "size": 3_400_000_000, "details": {"family": "qwen3"}},
                    {"name": "qwen3:8b", "size": 5_200_000_000, "details": {"family": "qwen3"}},
                    {"name": "bge-m3:latest", "size": 1_200_000_000, "details": {"family": "bert"}},
                    {"name": "nomic-embed-text:latest", "size": 300_000_000, "details": {"family": "nomic-bert"}},
                ]
            }

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: FakeResp())
    models = llm.list_ollama_models()
    assert [m["name"] for m in models] == ["qwen3.5:4b", "qwen3:8b"]
    assert models[0]["active"] is True
    assert models[1]["active"] is False
    assert models[0]["is_embed"] is False
    assert models[0]["size_gb"] > 0

    def raise_conn(*a, **kw):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "get", raise_conn)
    fallback = llm.list_ollama_models()
    assert fallback == [{"name": "qwen3.5:4b", "size_gb": 0.0, "is_embed": False, "active": True}]


def test_unload_model_sends_keep_alive_zero_and_handles_errors(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    monkeypatch.setattr(config, "OLLAMA_URL", "http://localhost:11434")

    calls = []

    class FakeResp:
        def raise_for_status(self):
            pass

    def fake_post(url, json=None, timeout=None):
        calls.append((url, json, timeout))
        return FakeResp()

    monkeypatch.setattr(httpx, "post", fake_post)
    assert llm.unload_model("qwen3:8b") is True
    assert llm.unload_model() is True
    assert calls[0][0] == "http://localhost:11434/api/generate"
    assert calls[0][1] == {"model": "qwen3:8b", "keep_alive": 0}
    assert calls[1][1] == {"model": "qwen3.5:4b", "keep_alive": 0}

    def fail_post(*a, **kw):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", fail_post)
    assert llm.unload_model("qwen3:8b") is False


def test_chat_uses_configured_num_ctx_and_timeout(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3:8b")
    monkeypatch.setattr(config, "LLM_NUM_CTX", 16384)
    monkeypatch.setattr(config, "LLM_TIMEOUT", 240)

    captured = {}

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": '{"ok": true}'}, "prompt_eval_count": 5, "eval_count": 2}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        captured["timeout"] = timeout
        return FakeResp()

    monkeypatch.setattr(httpx, "post", fake_post)
    res, tokens = llm.chat_json("sys", "usr", {"type": "object", "properties": {"ok": {"type": "boolean"}}})
    assert res == {"ok": True}
    assert tokens == {"input": 5, "output": 2}
    assert captured["timeout"] == 240
    assert captured["json"]["options"]["num_ctx"] == 16384


def test_api_models_and_switch_model(app_env, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    monkeypatch.setattr(config, "EMBED_MODEL", "bge-m3")

    class FakeTagsResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "models": [
                    {"name": "qwen3.5:4b", "size": 3_400_000_000},
                    {"name": "qwen3:8b", "size": 5_200_000_000},
                    {"name": "bge-m3:latest", "size": 1_200_000_000},
                ]
            }

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: FakeTagsResp())
    unloaded = []
    monkeypatch.setattr(llm, "unload_model", lambda name=None: unloaded.append(name) or True)

    client = TestClient(api.app)
    res_list = client.get("/api/models")
    assert res_list.status_code == 200
    payload = res_list.json()
    assert payload["current"] == "qwen3.5:4b"
    assert payload["provider"] == "ollama"
    assert [m["name"] for m in payload["models"]] == ["qwen3.5:4b", "qwen3:8b"]

    # 拒絕空值、不存在模型與 embedding 模型
    assert client.post("/api/model", json={"model": "   "}).status_code == 400
    assert client.post("/api/model", json={"model": "nonexistent:14b"}).status_code == 400
    assert client.post("/api/model", json={"model": "bge-m3:latest"}).status_code == 400
    assert config.LLM_MODEL == "qwen3.5:4b"
    assert unloaded == []

    # 成功切換模型：卸載舊模型、更新 config.LLM_MODEL 並回傳 /api/info 結構
    res_switch = client.post("/api/model", json={"model": "qwen3:8b"})
    assert res_switch.status_code == 200
    info_data = res_switch.json()
    assert info_data["model"] == "qwen3:8b"
    assert "doc_count" in info_data and "starters" in info_data
    assert config.LLM_MODEL == "qwen3:8b"
    assert unloaded == ["qwen3.5:4b"]

    # /api/models 反映更新後的 current 與 active
    after_list = client.get("/api/models").json()
    assert after_list["current"] == "qwen3:8b"
    assert {m["name"]: m["active"] for m in after_list["models"]} == {
        "qwen3.5:4b": False,
        "qwen3:8b": True,
    }


def test_pure_rag_skips_wiki_route_and_retrieve(app_env, tmp_path, monkeypatch):
    wiki_root = tmp_path / "wiki"
    pages_dir = wiki_root / "pages"
    pages_dir.mkdir(parents=True)
    (pages_dir / "wiki-travel.md").write_text(
        "---\n"
        "title: 出差補助彙整\n"
        "wiki_type: topic\n"
        "compiled_date: 2026-11-23\n"
        "sources: [REG-003]\n"
        "---\n\n"
        "## 現行結論\n"
        "國內出差日支費每日 800 元。\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "KB", "custom_pure_rag")
    monkeypatch.setitem(config.WIKI_DIRS, "custom_pure_rag", wiki_root)
    wiki.WikiIndex._cache = None

    ingest(
        "travel.txt",
        "差旅費用辦法\n生效日期：2026-01-01\n第一條 國內出差日支費每日 800 元。\n".encode(),
    )

    monkeypatch.setattr(config, "PURE_RAG", True)
    monkeypatch.setattr(wiki, "route", lambda *a, **kw: pytest.fail("PURE_RAG 不應呼叫 wiki.route()"))
    monkeypatch.setattr(wiki, "retrieve_wiki", lambda *a, **kw: pytest.fail("PURE_RAG 不應呼叫 wiki.retrieve_wiki()"))
    monkeypatch.setattr(wiki.WikiIndex, "current", classmethod(lambda cls: pytest.fail("PURE_RAG 不應讀取 WikiIndex")))

    app_env["reply"] = {
        "answerable": True,
        "missing": "",
        "direct_answer": "",
        "sentences": [{"text": "國內出差日支費每日 800 元。", "sources": [1]}],
    }
    res = answer_question("國內出差日支費每日多少元？")
    assert res["status"] == "grounded"
    assert res["trace"]["route_mode"] == "rag_only"
    assert all(s["role"] != "wiki" for s in res["sources"])


def test_eval_cli_parses_model_and_pure_rag(monkeypatch, tmp_path):
    q_file = tmp_path / "q.json"
    q_file.write_text("[]", encoding="utf-8")

    parser = run_eval.build_parser()
    parsed = parser.parse_args(["--model", "qwen3:8b", "--pure-rag", "--no-report"])
    assert parsed.model == "qwen3:8b"
    assert parsed.pure_rag is True
    assert parsed.no_report is True

    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    monkeypatch.setattr(config, "PURE_RAG", False)
    # run_eval.main() 會改知識庫與資料庫路徑；先登記原值，測試結束後自動還原
    monkeypatch.setattr(config, "KB", config.KB)
    monkeypatch.setattr(config, "DB_PATH", config.DB_PATH)
    monkeypatch.setattr(run_eval, "fresh_index", lambda *a, **kw: None)
    monkeypatch.setattr(run_eval, "run", lambda *a, **kw: [])

    run_eval.main(["--questions", str(q_file), "--model", "qwen3.5:9b", "--pure-rag", "--no-report"])
    assert config.LLM_MODEL == "qwen3.5:9b"
    assert config.PURE_RAG is True


def test_docqa_main_supports_model_override(monkeypatch, tmp_path):
    captured = {}
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    # main() 會切換知識庫；先登記原值，測試結束後自動還原，不影響其他測試
    monkeypatch.setattr(config, "KB", config.KB)
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", config.DB_PATH)
    monkeypatch.setattr(cli_main, "warm_up", lambda: None)
    monkeypatch.setattr(cli_main, "seed", lambda: None)
    monkeypatch.setattr(cli_main.uvicorn, "run", lambda *a, **kw: captured.update({"port": kw.get("port")}))
    monkeypatch.setattr("sys.argv", ["docqa", "blank", "--port", "8123", "--model", "qwen3:8b"])

    cli_main.main()
    assert config.LLM_MODEL == "qwen3:8b"
    assert captured["port"] == 8123


def test_switch_model_rejected_in_openai_mode(app_env, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(config, "LLM_MODEL", "gpt-x")
    client = TestClient(api.app)
    assert client.post("/api/model", json={"model": "qwen3:8b"}).status_code == 400
    assert config.LLM_MODEL == "gpt-x"


def test_trim_for_model_caps_passages_and_prioritizes_newer_sources():
    from docqa.pipeline import _trim_for_model

    passages = [
        {"n": 1, "role": "retrieved", "note": "", "text": "A" * 1000},
        {"n": 2, "role": "wiki", "note": "", "text": "B" * 1000},
        {"n": 3, "role": "amendment", "note": "本段部分內容已被修改", "text": "C" * 3000},
        {"n": 4, "role": "amendment", "note": "修改《規章》的公告，以此為準", "text": "D" * 1000},
        {"n": 5, "role": "amendment", "note": "本段部分內容已被修改", "text": "E" * 3000},
    ]
    trimmed = _trim_for_model(passages, max_passages=4, max_chars=3500)
    kept = [p["n"] for p in trimmed]
    # 必須優先保留 retrieved(1)、wiki(2)、最新修正公告(4)，捨棄超長舊條文(3, 5)
    assert kept == [1, 2, 4]
