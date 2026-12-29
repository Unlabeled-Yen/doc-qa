"""版本、公告修改、撤回這些判斷都是程式規則，不需要模型就能測。"""

import numpy as np

from docqa import llm
from docqa.answer import is_yes_no
from docqa.conflict import _chronological, _different_products, _differs, _disjoint_temporal_scope, judge
from docqa.meta import extract, title_key
from docqa.search import BM25, hybrid, second_hop_query, sub_questions, tokenize
from docqa.textnorm import facts, quantities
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


def test_title_only_amendment_binds_to_newest_version_when_v1_and_v2_coexist():
    v1 = doc(1, "館際互借辦法", version="1.0", effective_date="2025-01-01")
    v2 = doc(2, "館際互借辦法", version="2.0", effective_date="2026-01-01")
    amend = doc(3, "修正《館際互借辦法》收費標準", announce_date="2026-03-01")
    texts = {3: "修正《館際互借辦法》第三條，每件改收 120 元。"}
    state = resolve([v1, v2, amend], texts, today="2026-06-01")
    assert state["superseded"] == {1: 2}
    assert [(a["source"], a["target"], a["clauses"]) for a in state["amendments"]] == [(3, 2, [3])]

    # 介於 v1 與 v2 之間的舊公告不應套到較新的 v2
    old_amend = doc(4, "修正《館際互借辦法》", announce_date="2025-06-01")
    state2 = resolve([v1, v2, old_amend], {4: "修正《館際互借辦法》第三條。"}, today="2026-06-01")
    assert state2["amendments"] == []

    # 以標題廢止時，新舊兩版一併廢止，不會退回舊版
    revoke = doc(5, "廢止《館際互借辦法》公告", announce_date="2026-04-01")
    state3 = resolve([v1, v2, revoke], {5: "即日起廢止《館際互借辦法》。"}, today="2026-06-01")
    assert state3["revoked"] == {1: 5, 2: 5}


def test_fallback_reference_and_informal_email_do_not_revoke_rules():
    rule = doc(1, "差旅費用辦法", effective_date="2026-01-01", doc_no="REG-003")
    bad_ann = doc(2, "住宿上限調整公告", effective_date="2026-06-01", doc_no="ANN-015", status="void")
    revoke_ann = doc(3, "撤回 ANN-015 說明公告", effective_date="2026-05-08", doc_no="ANN-016")
    fix_ann = doc(4, "住宿上限調整公告（更正版）", effective_date="2026-06-01", doc_no="ANN-018")
    email = doc(5, "台中住宿費誤用已撤回公告的更正", effective_date="2026-08-27", doc_no="EML-034")
    texts = {
        2: "修正《差旅費用辦法》第 7 條。",
        3: "撤回 ANN-015 公告，該公告停止適用，住宿費上限恢復依《差旅費用辦法》（REG-003）現行規定辦理。",
        4: "本公告修正《差旅費用辦法》（REG-003）第 7 條。ANN-015（2026-05-06 發布）已由 ANN-016（2026-05-08）撤回。",
        5: "- 寄件人：甲\n- 收件人：乙\n你引用的 ANN-015 已由 ANN-016 撤回，現行依據是 ANN-018。",
    }
    state = resolve([rule, bad_ann, revoke_ann, fix_ann, email], texts, today="2026-12-28")
    assert 1 not in state["revoked"] and 3 not in state["revoked"] and 4 not in state["revoked"]
    assert [(a["source"], a["target"]) for a in state["amendments"]] == [(4, 1)]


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
    assert wrong_number["sources"] == [1, 2]  # 標錯編號但別段有寫且單位一致，改引用那段
    assert invented["unsupported"] == ["5000"]
    assert fake_source["uncited"]

    # 單位不同（10 天 vs 10 人）或屬於舊版對照段時，不能拿來洗過引用檢查
    (unit_mismatch,) = check(
        [{"text": "期限是10天", "sources": [1]}],
        [
            {"n": 1, "context": "《甲》", "text": "上限三千元。"},
            {"n": 2, "context": "《乙》", "text": "名額上限十人。"},
            {"n": 3, "context": "《甲舊版》", "text": "期限十日。", "role": "old_version"},
        ],
        "期限多久？",
    )
    assert unit_mismatch["unsupported"] == ["10"]
    assert unit_mismatch["sources"] == [1]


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


def test_announcement_subject_used_for_any_unit_notice():
    lines = [(1, "市立圖書館 讀者服務組公告"), (1, "公告編號：LIB-2026-01"), (1, "主旨：修正借閱辦法第三條")]
    meta1 = extract("a.txt", lines)
    assert meta1["title"] == "修正借閱辦法第三條" and meta1["doc_no"] == "LIB-2026-01"

    revoke_lines = [(1, "市立圖書館 讀者服務組公告"), (1, "主旨：撤回 LIB-2026-01 公告"), (1, "公告日期：2026-04-01")]
    meta2 = extract("b.txt", revoke_lines)
    assert meta2["title"] == "撤回 LIB-2026-01 公告"

    rule = doc(1, "借閱辦法", effective_date="2026-01-01")
    amend = doc(2, meta1["title"], announce_date="2026-03-01", doc_no=meta1["doc_no"])
    revoke = doc(3, meta2["title"], announce_date="2026-04-01")
    texts = {2: "修正《借閱辦法》第三條，借期改為 30 日。", 3: "撤回 LIB-2026-01 公告，恢復原規定。"}
    state = resolve([rule, amend, revoke], texts, today="2026-06-01")
    assert state["revoked"] == {2: 3} and state["amendments"] == []


def test_unit_aware_conflict_differs():
    assert quantities("最少滿 4 人、每次 2 小時。") == {"人": {"4"}, "小時": {"2"}}
    assert _differs("討論室預約須最少滿 4 人、每次 2 小時。", "討論室預約滿 2 人、每次 2 小時。")
    assert _differs("超過 48 小時即失效。", "超過 3 天即失效。")
    assert not _differs("超過 48 小時即失效。", "超過 2 天即失效。")
    # 條號第六條不可與每日 1 次互比；下一位指稱詞、每月幾號與持續天數也不誤判
    assert not _differs("依第六條規定，逾期未歸還者暫停借閱權。", "館際互借每日限申請 1 次。")
    assert not _differs("於每月 10 日及 25 日撥款。", "應於結束後 30 天內提出申請。")
    assert not _differs("暫置架上的物品最多保留十四天。", "逾時未取者，下一位使用者得將樣品移至暫置架。")
    # 不同型號產品與不同明確生效日的文件不屬於「分不出新舊的矛盾」
    assert _different_products(
        {"title": "產品規格書 YC-VB-250"}, "DC 12-24V", {"title": "產品規格書 YC-VB-355"}, "24 VDC"
    )
    assert _different_products(
        {"title": "保固"}, "YC-PS-330X 保固 36 個月", {"title": "維修"}, "YC-GW-100 保固 12 個月"
    )
    assert _different_products(
        {"title": "保固"}, "防爆型產品｜YC-PS-330X｜36 個月", {"title": "合約"}, "| 配件與耗材 | AC | 6 個月 |"
    )
    assert not _different_products({"title": "員工手冊"}, "每 90 天更換", {"title": "資安規範"}, "每 180 天更換")
    assert _chronological({"date": "2026-01-01"}, {"date": "2026-08-01"})
    assert not _chronological({"date": ""}, {"date": ""})
    assert not _chronological({"date": "2026-05-01"}, {"date": "2026-05-01"})
    # 不同季度或不同日曆月份屬於不同時段事件，非互相矛盾
    assert _disjoint_temporal_scope("2026 年第二季盤點日為 6 月 26 日。", "2026 年第三季盤點日為 9 月 24 日。")
    assert _disjoint_temporal_scope("06-26 第二季盤點日下午停止出貨。", "12-24 第四季盤點日下午停止出貨。")
    assert not _disjoint_temporal_scope("TH 系列標準交期為 8 週。", "TH 系列標準交期為 24 週。")


def test_cycle_conflict_judge_requires_both_sentences(monkeypatch):
    def fake_chat(system, user, schema):
        return {"answers": "句子：圖書" in user}, {"input": 10, "output": 2}

    monkeypatch.setattr(llm, "chat_json", fake_chat)
    pa = {"n": 1, "doc_id": 1, "context": "《圖書借閱辦法》"}
    pb = {"n": 2, "doc_id": 2, "context": "《平板借用辦法》"}
    pairs = [(pa, "圖書逾期每日收取滯納金 10 元。", pb, "平板逾期每小時收取滯納金 30 元。")]
    confirmed, _ = judge("圖書逾期一天罰多少錢？", pairs)
    assert confirmed == []


def test_yes_no_question_detection():
    for q in [
        "氣瓶錶頭剩 1.2 MPa 還能繼續用嗎？",
        "零件放超過時間了，領班叫人烤一烤就能直接上線嗎？",
        "這台機器能不能自己操作？",
        "預約討論室是否需要證件？",
        "這樣做行不行？",
    ]:
        assert is_yes_no(q), q
    for q in [
        "一件收多少處理費？",
        "料號 SN-DIE-5583-A 那顆晶片，袋子打開以後最久能在線上放多久？",
        "出差住飯店一個晚上最多能報多少？",
        "這張證件還能借幾本書？",
    ]:
        assert not is_yes_no(q), q
