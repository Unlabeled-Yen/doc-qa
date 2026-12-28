"""版本、公告修改、撤回這些判斷都是程式規則，不需要模型就能測。"""

import numpy as np

from docqa.conflict import _differs
from docqa.meta import extract, title_key
from docqa.search import BM25, hybrid, second_hop_query, sub_questions, tokenize
from docqa.textnorm import facts
from docqa.verify import check
from docqa.versions import diff, resolve


def doc(i, title, **meta):
    base = {"id": i, "title": title, "version": "", "effective_date": "", "announce_date": ""}
    return base | {"doc_no": "", "status": ""} | meta


def test_facts_normalizes_writing_styles():
    assert facts("三日前") == facts("3 天前") == {"3"}
    assert facts("中華民國115年3月1日") == facts("2026-03-01") == {"2026-03-01"}
    assert facts("新臺幣兩萬元") == facts("20,000元")
    assert facts("一般統一規定") == set()


def test_metadata_from_body_and_header_block():
    meta = extract("x.pdf", [(1, "差旅辦法"), (1, "版本：2.0"), (1, "生效日期：115年3月1日")])
    assert (meta["title"], meta["version"], meta["effective_date"]) == ("差旅辦法", "2.0", "2026-03-01")
    front = ["---", "title: 備品管理要點", "version: v3", "effective_date: 2026-05-01", "status: 已廢止", "---"]
    meta = extract("x.md", [(None, t) for t in front])
    assert meta == meta | {"title": "備品管理要點", "version": "3", "effective_date": "2026-05-01", "status": "void"}


def test_version_words_share_one_key_but_dated_minutes_do_not():
    assert title_key("差旅辦法（2025年版）") == title_key("差旅辦法 v2.0") == title_key("差旅辦法")
    assert title_key("週會紀錄 2026-01-05") != title_key("週會紀錄 2026-01-12")


def test_newer_version_supersedes_older():
    docs = [doc(1, "差旅辦法", effective_date="2025-01-01"), doc(2, "差旅辦法", effective_date="2026-01-01")]
    assert resolve(docs, {}, today="2026-06-01")["superseded"] == {1: 2}


def test_future_version_is_not_applied_yet():
    docs = [doc(1, "差旅辦法", effective_date="2025-01-01"), doc(2, "差旅辦法", effective_date="2027-01-01")]
    state = resolve(docs, {}, today="2026-06-01")
    assert state["pending"] == {2} and state["superseded"] == {}


def test_no_dates_means_undecidable():
    state = resolve([doc(1, "門禁管理規定"), doc(2, "門禁管理規定")], {}, today="2026-06-01")
    assert state["unordered"] == [[1, 2]]


RULE = doc(1, "門禁管理規定", effective_date="2025-01-01")
NOTICE = doc(2, "修正門禁管理規定公告", announce_date="2026-02-01", doc_no="A-002")


def test_announcement_amends_a_clause():
    texts = {2: "修正《門禁管理規定》第三條，訪客須提前二日登記。"}
    (amendment,) = resolve([RULE, NOTICE], texts, today="2026-06-01")["amendments"]
    assert (amendment["source"], amendment["target"], amendment["kind"], amendment["clauses"]) == (2, 1, "amend", [3])


def test_revoked_announcement_stops_applying():
    revoke = doc(3, "撤回公告", announce_date="2026-03-01")
    texts = {2: "修正《門禁管理規定》第三條。", 3: "撤回 A-002 公告，仍依原規定辦理。"}
    state = resolve([RULE, NOTICE, revoke], texts, today="2026-06-01")
    assert state["revoked"] == {2: 3} and state["amendments"] == []


def test_proposal_is_not_a_decision():
    minutes = doc(3, "三月份會議紀錄", announce_date="2026-03-01")
    texts = {3: "與會者建議修正《門禁管理規定》第三條，尚未決議。"}
    assert resolve([RULE, minutes], texts, today="2026-06-01")["amendments"] == []


def test_older_announcement_cannot_amend_newer_rule():
    newer = doc(1, "門禁管理規定", effective_date="2026-05-01")
    texts = {2: "修正《門禁管理規定》第三條。"}
    assert resolve([newer, NOTICE], texts, today="2026-06-01")["amendments"] == []


def test_diff_reports_only_changed_sentences():
    changes = diff("上限1800元。超過部分自付。", "上限2200元。超過部分自付。")
    assert changes == [{"old": "上限1800元。", "new": "上限2200元。"}]


def test_bigram_and_bm25_prefer_exact_terms():
    assert tokenize("料號AB-12保固") == ["ab-12", "料號", "保固"]
    scores = BM25(["料號 AB-12 保固兩年", "料號 CD-34 保固一年"]).scores("AB-12 保固多久")
    assert scores[0] > scores[1]


PASSAGES = [{"n": 1, "context": "《甲》", "text": "上限三千元。"}, {"n": 2, "context": "《乙》", "text": "期限十日。"}]


def test_citation_check():
    good, wrong_number, invented, fake_source = check(
        [
            {"text": "1. 上限是3,000元", "sources": [1]},
            {"text": "期限是10天", "sources": [1]},
            {"text": "上限是5000元", "sources": [1]},
            {"text": "可以申請", "sources": [9]},
        ],
        PASSAGES,
        "上限多少？",
    )
    assert good["unsupported"] == [] and good["sources"] == [1]
    assert wrong_number["sources"] == [1, 2]  # 標錯編號但別段有寫，改引用那段
    assert invented["unsupported"] == ["5000"]
    assert fake_source["uncited"]


def test_vector_top_hits_survive_rrf():
    vectors = np.eye(12, dtype=np.float32)
    query = np.zeros(12, dtype=np.float32)
    query[11] = 1  # 第 11 段向量最像，但字面完全沒中
    keyword = np.array([5.0] * 11 + [0.0])
    assert 11 in [r["index"] for r in hybrid(query, keyword, vectors, top_k=5)]


def test_two_questions_are_split():
    assert len(sub_questions("新人什麼時候受訓？筆電幾年可以換？")) == 2
    assert sub_questions("筆電幾年可以換？") == []


def test_frequency_words_count_as_difference():
    assert _differs("每次上線前都要測試一次。", "每週一早上測試一次。")
    assert _differs("密碼每九十天必須更換一次。", "密碼每一百八十天更換一次即可。")
    assert not _differs("每週一測試一次。", "每週一早上測試。")


def test_second_hop_uses_lines_mentioning_the_code():
    query = second_hop_query("AB-1234-C 可以放多久？", ["AB-1234-C 屬於三級\n其他內容", "無關"])
    assert "三級" in query and "其他內容" not in query
    assert second_hop_query("可以放多久？", ["AB-1234-C 屬於三級"]) == ""


def test_reference_words_are_not_numbers():
    assert facts("下一位使用者") == set() and facts("同一天") == set()
    assert facts("一天前") == {"1"} and facts("測試一次") == {"1"}
