from fastapi.testclient import TestClient

from docqa import api, config, llm, wiki
from docqa.ingest import ingest
from docqa.pipeline import Index, answer_question


def test_wiki_router_modes(monkeypatch):
    monkeypatch.setattr(config, "KB", "yuecheng")
    assert wiki.route("2026 年第三季資料閘道器（GW）海外營收多少？")[0] == "erp_wiki"
    assert wiki.route("台中倉現在還有多少個 YC-TH-210？")[0] == "erp_wiki"
    assert wiki.route("YC-VB-250 的供電電壓與防護等級是多少？")[0] == "rag_only"
    assert wiki.route("研發部要買一台 50 萬元的伺服器，要經過哪些人簽核？")[0] == "hybrid_both"


def test_wiki_router_without_profile_always_queries_both_layers(monkeypatch):
    monkeypatch.setattr(config, "KB", "no_profile_kb")
    assert wiki.route("2026 年第三季營收多少？")[0] == "hybrid_both"


def test_dual_layer_hybrid_and_delta_override_on_newer_announcement(app_env, tmp_path, monkeypatch):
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

    monkeypatch.setattr(config, "KB", "custom_hybrid")
    monkeypatch.setitem(config.WIKI_DIRS, "custom_hybrid", wiki_root)
    wiki.WikiIndex._cache = None

    # 1. 匯入基準日前的原辦法（2026-01-01），尚未有新公告時應可同時檢索到原辦法與 Wiki 彙整頁
    ingest(
        "travel.txt",
        (
            "差旅費用辦法\n文件編號：REG-003\n生效日期：2026-01-01\n"
            "第六條 日支費\n國內出差日支費為每日 800 元。\n"
        ).encode(),
    )
    index1 = Index.current()
    qv = llm.embed(["國內出差日支費每日多少元？"])[0]
    w_hits1, overrides1, _ = wiki.retrieve_wiki("國內出差日支費每日多少元？", qv, "hybrid_both", index1)
    assert len(w_hits1) == 1 and overrides1 == []
    assert w_hits1[0]["role"] == "wiki"

    # API 也能列出並讀取負數 doc_id 的 Wiki 頁面全文
    client = TestClient(api.app)
    all_docs = client.get("/api/documents?include_wiki=true").json()
    wiki_doc = next(d for d in all_docs if d["id"] < 0)
    assert wiki_doc["category"] == "wiki"
    detail = client.get(f"/api/documents/{wiki_doc['id']}").json()
    assert detail["title"] == "出差補助彙整" and len(detail["chunks"]) == 1
    raw_res = client.get(f"/api/documents/{wiki_doc['id']}/file")
    assert raw_res.status_code == 200 and "800 元" in raw_res.text

    # 2. 現場匯入一張晚於 Wiki 整理基準日（2026-12-28 > 2026-11-23）的新修改公告：
    #    Delta Override 必須自動攔截並排除舊的 Wiki 800 元段落，確保以最新一手 1,000 元公告為準！
    ingest(
        "ann_new.txt",
        (
            "岳澄感測人資行政部公告\n"
            "公告編號：ANN-2026-099\n"
            "生效日期：2026-12-28\n"
            "主旨：修正《差旅費用辦法》第 6 條日支費標準\n"
            "修正《差旅費用辦法》（REG-003）第六條，國內出差日支費由每日 800 元調整為每日 1,000 元。\n"
        ).encode(),
    )
    index2 = Index.current()
    w_hits2, overrides2, _ = wiki.retrieve_wiki("國內出差日支費每日多少元？", qv, "hybrid_both", index2)
    assert w_hits2 == []
    assert len(overrides2) == 1 and "Delta Override" in overrides2[0]

    app_env["reply"] = {
        "answerable": True,
        "missing": "",
        "direct_answer": "",
        "sentences": [{"text": "自生效日起國內出差日支費調整為每日 1,000 元。", "sources": [1]}],
    }
    res = answer_question("國內出差日支費每日多少元？")
    assert res["status"] == "version"
    assert any("Delta Override" in r for r in res["trace"]["rules"])
