import pytest

from docqa import config
from docqa.chunk import chunk
from docqa.parse import ParseError, _drop_headers_footers, _join_wrapped, parse, strip_frontmatter


@pytest.mark.parametrize(
    "name,data,message",
    [
        ("a.exe", b"x", "不支援"),
        ("a.txt", b"", "空檔案"),
        ("a.txt", b"  \n\n ", "沒有可讀"),
        ("a.txt", b"\x00\x01\x02", "二進位"),
        ("a.pdf", b"not a pdf", "打不開"),
    ],
)
def test_bad_files_give_clear_messages(name, data, message):
    with pytest.raises(ParseError, match=message):
        parse(name, data)


def test_size_limit(monkeypatch):
    monkeypatch.setattr(config, "MAX_FILE_MB", 0)
    with pytest.raises(ParseError, match="上限"):
        parse("a.txt", b"hello")


def test_big5_text_is_readable():
    lines, _ = parse("a.txt", "請假規則".encode("cp950"))
    assert lines == [(None, "請假規則")]


def test_repeated_header_and_page_numbers_are_removed():
    pages = [["某公司內部文件", f"內容{i}", f"第 {i} 頁"] for i in range(1, 4)]
    assert _drop_headers_footers(pages) == [["內容1"], ["內容2"], ["內容3"]]


def test_single_page_internal_rules_banner_is_removed():
    pages = [["市立圖書館 內部規章", "館際互借辦法", "第一條 申請資格", "讀者皆可申請。"]]
    assert _drop_headers_footers(pages) == [["館際互借辦法", "第一條 申請資格", "讀者皆可申請。"]]


def test_yaml_frontmatter_is_stripped_before_chunking():
    raw = "---\ntitle: 差旅費用辦法\ndoc_id: REG-003\nstatus: 現行\n---\n# 差旅費用辦法\n第一條 目的\n正文內容。\n"
    lines, _ = parse("a.md", raw.encode())
    body = strip_frontmatter(lines)
    assert all("doc_id" not in t and t != "---" for _, t in body)
    assert any("正文內容" in t for _, t in body)


def test_wrapped_lines_are_joined_but_headings_are_not():
    full = "出差人員應於返回之日起十日內檢附單據於費用系統送出核銷"
    lines = _join_wrapped([["第七條 核銷期限", full, "申請。", "第八條 簽核權限"]])
    assert [t for _, t in lines] == ["第七條 核銷期限", full + "申請。", "第八條 簽核權限"]


def test_sample_pdf_keeps_pages_and_articles():
    path = config.ROOT / "samples" / "yuecheng" / "regulations" / "travel-expense-2026.pdf"
    lines, _ = parse(path.name, path.read_bytes())
    chunks = chunk(lines)
    lodging = next(c for c in chunks if "第 7 條" in c.heading)
    assert "3,200" in lodging.text and lodging.page == 2
    assert max(c.page for c in chunks) >= 3
    assert not any("岳澄感測股份有限公司　內部文件" in c.text for c in chunks)


def test_long_section_is_split_with_small_overlap():
    body = [(None, f"第{i}句說明內容很長很長很長。") for i in range(20)]
    chunks = chunk([(None, "一、說明"), *body], limit=60)
    assert len(chunks) > 3 and all(c.heading == "一、說明" for c in chunks)
    assert max(len(c.text) for c in chunks) < 90
