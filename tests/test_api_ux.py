import httpx
from fastapi.testclient import TestClient

from docqa import api, config, store, versions
from docqa.ingest import ingest


def _make_pdf_bytes(text: str = "差旅規定：台北住宿每晚2200元。") -> bytes:
    """用 reportlab 產生最小合法 PDF 供測試。"""
    import io

    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def test_info_blank_and_with_docs(app_env, monkeypatch):
    monkeypatch.setattr(config, "KB", "blank")
    client = TestClient(api.app)

    empty_info = client.get("/api/info").json()
    assert empty_info["kb"] == "blank"
    assert empty_info["model"] == config.LLM_MODEL
    assert empty_info["embed_model"] == config.EMBED_MODEL
    assert empty_info["provider"] == config.LLM_PROVIDER
    assert empty_info["doc_count"] == 0
    assert empty_info["active_chunk_count"] == 0
    assert empty_info["starters"] == []

    ingest("rules.txt", "員工守則\n第一條 準時上班。\n".encode())
    filled_info = client.get("/api/info").json()
    assert filled_info["doc_count"] == 1
    assert filled_info["active_chunk_count"] >= 1
    assert len(filled_info["starters"]) == 4
    assert {s["category"] for s in filled_info["starters"]} == {"grounded", "version", "conflict", "insufficient"}


def test_info_yuecheng_starters(app_env, monkeypatch):
    client = TestClient(api.app)

    monkeypatch.setattr(config, "KB", "yuecheng")
    yc = client.get("/api/info").json()
    assert len(yc["starters"]) == 4
    assert [s["category"] for s in yc["starters"]] == ["version", "conflict", "grounded", "insufficient"]
    assert "台北" in yc["starters"][0]["question"]
    assert "YC-PE-140" in yc["starters"][2]["question"]


def test_health_ollama_ready_and_tag_matching(app_env, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    monkeypatch.setattr(config, "EMBED_MODEL", "bge-m3")

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "qwen3.5:4b"}, {"name": "bge-m3:latest"}]}

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: FakeResp())
    res = TestClient(api.app).get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["provider"] == "ollama"
    assert data["service_reachable"] is True
    assert data["llm_ready"] is True
    assert data["embed_ready"] is True


def test_health_ollama_missing_model_and_unreachable(app_env, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen3.5:4b")
    monkeypatch.setattr(config, "EMBED_MODEL", "bge-m3")

    class PartialResp:
        def raise_for_status(self):
            pass

        def json(self):
            # qwen3.5:9b 不應誤判為 qwen3.5:4b
            return {"models": [{"name": "qwen3.5:9b"}, {"name": "bge-m3:latest"}]}

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: PartialResp())
    res = TestClient(api.app).get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert data["service_reachable"] is True
    assert data["llm_ready"] is False
    assert data["embed_ready"] is True
    assert "qwen3.5:4b" in data["message"]

    def raise_connect(*a, **kw):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", raise_connect)
    down = TestClient(api.app).get("/api/health")
    assert down.status_code == 200
    down_data = down.json()
    assert down_data["ok"] is False
    assert down_data["service_reachable"] is False
    assert down_data["llm_ready"] is False
    assert down_data["embed_ready"] is False


def test_health_openai_provider(app_env, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(config, "LLM_MODEL", "gpt-x")
    monkeypatch.setattr(config, "EMBED_MODEL", "bge-m3")
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "https://api.example.com/v1")
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "bge-m3:latest"}]}

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: FakeResp())
    ok_res = TestClient(api.app).get("/api/health")
    assert ok_res.status_code == 200
    assert ok_res.json()["ok"] is True
    assert ok_res.json()["embed_ready"] is True

    # 向量一律走本機 Ollama：Ollama 沒開時不能回報就緒
    def raise_connect(*a, **kw):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", raise_connect)
    no_embed = TestClient(api.app).get("/api/health").json()
    assert no_embed["ok"] is False
    assert no_embed["llm_ready"] is True
    assert no_embed["embed_ready"] is False

    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    bad_res = TestClient(api.app).get("/api/health")
    assert bad_res.status_code == 200
    assert bad_res.json()["ok"] is False
    assert bad_res.json()["service_reachable"] is False


def test_rejects_cross_site_requests_and_oversized_uploads(app_env, monkeypatch):
    client = TestClient(api.app)
    files = [("files", ("a.md", "# 測試\n內容。\n".encode()))]
    evil = client.post("/api/documents", files=files, headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    same = client.post("/api/documents", files=files, headers={"Origin": "http://testserver"})
    assert same.status_code == 200

    monkeypatch.setattr(config, "MAX_FILES_PER_UPLOAD", 2)
    many = [("files", (f"f{i}.md", f"# 檔{i}\n第{i}條。\n".encode())) for i in range(3)]
    assert client.post("/api/documents", files=many).status_code == 400

    too_long = {"question": "追問", "history": ["字" * (config.MAX_HISTORY_CHARS + 1)]}
    assert client.post("/api/ask", json=too_long).status_code == 422


def test_edit_and_delete_missing_document_return_404(app_env):
    client = TestClient(api.app)
    assert client.patch("/api/documents/9999", json={"title": "x"}).status_code == 404
    assert client.delete("/api/documents/9999").status_code == 404


def test_documents_governance_categories_and_relations(app_env):
    r_v1 = ingest("travel_v1.txt", "差旅費用辦法\n生效日期：2024-01-01\n第一條 住宿上限1800元。\n".encode())
    r_v2 = ingest("travel_v2.txt", "差旅費用辦法\n生效日期：2025-01-01\n第一條 住宿上限2200元。\n".encode())
    r_amend = ingest(
        "amend.txt",
        "修正差旅費用辦法公告\n生效日期：2026-01-01\n第一條 修正《差旅費用辦法》，住宿上限調整為2500元。\n".encode(),
    )
    r_remote = ingest("remote.txt", "遠距工作辦法\n生效日期：2025-01-01\n第一條 每週可遠距2天。\n".encode())
    r_adj = ingest(
        "adj.txt",
        "遠距工作天數調整公告\n生效日期：2025-06-01\n第一條 調整《遠距工作辦法》為每週3天。\n".encode(),
    )
    r_rev = ingest(
        "revoke.txt",
        "撤回遠距工作天數調整公告\n生效日期：2025-07-01\n第一條 撤回《遠距工作天數調整公告》。\n".encode(),
    )
    r_draft = ingest("draft.txt", "狀態：草案\n加班費調整草案\n每小時加班費擬改為300元。\n".encode())
    r_pending = ingest("future.txt", "門禁管理規定\n生效日期：2099-01-01\n第一條 刷卡進出。\n".encode())
    r_undated = ingest("undated.txt", "餐廳禮儀\n用餐請保持安靜。\n".encode())

    docs = {d["id"]: d for d in TestClient(api.app).get("/api/documents").json()}

    assert docs[r_v1["doc_id"]]["category"] == "superseded"
    assert docs[r_v2["doc_id"]]["category"] == "amended"
    assert docs[r_amend["doc_id"]]["category"] == "amended"
    assert docs[r_remote["doc_id"]]["category"] == "active"
    assert docs[r_adj["doc_id"]]["category"] == "void"
    assert docs[r_rev["doc_id"]]["category"] == "active"
    assert docs[r_draft["doc_id"]]["category"] == "draft"
    assert docs[r_pending["doc_id"]]["category"] == "pending"

    assert docs[r_v1["doc_id"]]["has_date"] is True
    assert docs[r_undated["doc_id"]]["has_date"] is False
    assert docs[r_v1["doc_id"]]["family_key"] == versions.title_key("差旅費用辦法")
    assert docs[r_v1["doc_id"]]["family_key"] == docs[r_v2["doc_id"]]["family_key"]
    assert docs[r_v1["doc_id"]]["has_raw_file"] is False

    v1_rels = {(r["kind"], r["doc_id"]) for r in docs[r_v1["doc_id"]]["relations"]}
    assert ("superseded_by", r_v2["doc_id"]) in v1_rels

    v2_rels = {(r["kind"], r["doc_id"]) for r in docs[r_v2["doc_id"]]["relations"]}
    assert ("supersedes", r_v1["doc_id"]) in v2_rels
    assert ("amended_by", r_amend["doc_id"]) in v2_rels

    amend_rels = {(r["kind"], r["doc_id"]) for r in docs[r_amend["doc_id"]]["relations"]}
    assert ("amends", r_v2["doc_id"]) in amend_rels

    adj_rels = {(r["kind"], r["doc_id"]) for r in docs[r_adj["doc_id"]]["relations"]}
    assert ("revoked_by", r_rev["doc_id"]) in adj_rels

    rev_rels = {(r["kind"], r["doc_id"]) for r in docs[r_rev["doc_id"]]["relations"]}
    assert ("revokes", r_adj["doc_id"]) in rev_rels


def test_upload_persists_raw_file_and_delete_cleans_up(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "KB", "blank")
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    client = TestClient(api.app)

    content = "# 測試手冊\n\n第一條 測試內容。\n".encode()
    res = client.post("/api/documents", files=[("files", ("guide.md", content))]).json()
    assert len(res) == 1
    item = res[0]
    assert item["status"] == "added"
    doc_id = item["doc_id"]
    assert item["doc"]["id"] == doc_id
    assert item["doc"]["has_raw_file"] is True

    saved_path = tmp_path / "uploads" / "blank" / f"{doc_id}.md"
    assert saved_path.is_file()
    assert saved_path.read_bytes() == content

    # Duplicate upload also includes doc
    dup = client.post("/api/documents", files=[("files", ("guide_copy.md", content))]).json()[0]
    assert dup["status"] == "duplicate"
    assert dup["doc_id"] == doc_id
    assert dup["doc"]["id"] == doc_id

    # Delete removes both DB record and uploaded raw file
    del_res = client.delete(f"/api/documents/{doc_id}")
    assert del_res.status_code == 200
    assert not saved_path.exists()
    assert client.get(f"/api/documents/{doc_id}").status_code == 404


def test_document_detail_and_file_streaming(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "KB", "blank")
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    client = TestClient(api.app)

    pdf_bytes = _make_pdf_bytes("Rule 1: Keep safe.")
    md_bytes = "# 資安規定\n\n第一條 密碼定期更換。\n".encode()
    txt_bytes = "通知\n\n本通知為純文字。\n".encode()

    up = client.post(
        "/api/documents",
        files=[
            ("files", ("policy.pdf", pdf_bytes)),
            ("files", ("sec.md", md_bytes)),
            ("files", ("note.txt", txt_bytes)),
        ],
    ).json()
    pdf_id, md_id, txt_id = (u["doc_id"] for u in up)

    detail = client.get(f"/api/documents/{md_id}").json()
    assert detail["id"] == md_id
    assert len(detail["chunks"]) >= 1
    assert set(detail["chunks"][0].keys()) == {"id", "seq", "heading", "clause", "page", "page_end", "text"}

    assert client.get("/api/documents/99999").status_code == 404
    assert client.get("/api/documents/99999/file").status_code == 404

    pdf_res = client.get(f"/api/documents/{pdf_id}/file")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.headers["content-disposition"] == "inline"
    assert pdf_res.content == pdf_bytes

    md_res = client.get(f"/api/documents/{md_id}/file")
    assert md_res.status_code == 200
    assert md_res.headers["content-type"].startswith("text/markdown")
    assert md_res.headers["content-disposition"] == "inline"
    assert md_res.content == md_bytes

    txt_res = client.get(f"/api/documents/{txt_id}/file")
    assert txt_res.status_code == 200
    assert txt_res.headers["content-type"].startswith("text/plain")
    assert txt_res.headers["content-disposition"] == "inline"
    assert txt_res.content == txt_bytes


def test_sample_nested_file_lookup_and_traversal_protection(app_env, tmp_path, monkeypatch):
    sample_root = tmp_path / "samples" / "custom"
    nested = sample_root / "nested"
    nested.mkdir(parents=True)
    sample_file = nested / "manual.md"
    sample_file.write_text("# 操作手冊\n\n步驟一：開機。\n", encoding="utf-8")

    outside = tmp_path / "secret.txt"
    outside.write_text("TOP SECRET", encoding="utf-8")
    escape_link = nested / "escape.txt"
    escape_link.symlink_to(outside)

    monkeypatch.setitem(config.KNOWLEDGE_BASES, "custom", ("自訂", sample_root, None))
    monkeypatch.setattr(config, "KB", "custom")
    monkeypatch.setattr(config, "DB_DIR", tmp_path / "var")

    r_ok = ingest("manual.md", sample_file.read_bytes())
    doc_ok = r_ok["doc_id"]

    # 插入惡意路徑紀錄與指向外部的 symlink 紀錄
    with store.connect() as db:
        cur1 = db.execute(
            "INSERT INTO docs(filename,sha256,title,version,effective_date,announce_date,doc_no,status,notes) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            ("../../secret.txt", "hash1", "惡意", "", "", "", "", "", "[]"),
        )
        bad_id = cur1.lastrowid
        cur2 = db.execute(
            "INSERT INTO docs(filename,sha256,title,version,effective_date,announce_date,doc_no,status,notes) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            ("escape.txt", "hash2", "越權連結", "", "", "", "", "", "[]"),
        )
        link_id = cur2.lastrowid

    client = TestClient(api.app)
    res_ok = client.get(f"/api/documents/{doc_ok}/file")
    assert res_ok.status_code == 200
    assert "步驟一" in res_ok.text

    assert client.get(f"/api/documents/{bad_id}/file").status_code == 404
    assert client.get(f"/api/documents/{link_id}/file").status_code == 404


def test_static_assets_safe_when_missing_and_served_when_present(app_env, tmp_path, monkeypatch):
    missing_assets = tmp_path / "missing_assets"
    monkeypatch.setattr(api, "ASSETS_DIR", missing_assets)
    client = TestClient(api.app)

    assert client.get("/").status_code == 200
    assert client.get("/assets/index.js").status_code == 404

    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (tmp_path / "outside.js").write_text("console.log('secret');", encoding="utf-8")
    monkeypatch.setattr(api, "ASSETS_DIR", assets_dir)

    ok = client.get("/assets/app.js")
    assert ok.status_code == 200
    assert "javascript" in ok.headers["content-type"]
    assert "console.log('ok');" in ok.text

    assert client.get("/assets/../outside.js").status_code == 404
