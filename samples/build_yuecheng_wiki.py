"""建立「岳澄感測」雙層 Hybrid 知識庫的 Wiki 主題頁與 ERP 程式統計摘要頁（samples/yuecheng-wiki/）。

結合：
1. 第四週（384 份知識庫版）已核對公告與撤回關係的 7 篇 Wiki 主題頁
2. 第三週跨文件流程與制度整合的 7 篇 Wiki 主題頁（採購簽核、請假代理、保固、盤點出貨、銷售／採購合約、分機代理）
3. 由 ERP / 客服 CSV 用程式精確計算產生的 4 篇統計與月報摘要頁（費用、營收、庫存快照、客訴統計）

全部統一轉換品牌與料號（曜衡 -> 岳澄、YH- -> YC-），並標註整理基準日（compiled_date: 2026-11-23）與原始依據文號，
供 docqa/wiki.py 做雙層 Hybrid 分流檢索與新公告 Delta Override 時間戳裁決。

執行：uv run python samples/build_yuecheng_wiki.py
"""

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "yuecheng-wiki"
PAGES_OUT = OUT / "pages"

G05_AGENT_WIKI = ROOT.parent / "g05-agent" / "wiki" / "pages"
G05_HYBRID_WIKI = ROOT.parent / "g05-hybrid" / "wiki" / "pages"
G05_HYBRID_KB = ROOT.parent / "g05-hybrid" / "knowledge-base"

COMPILED_DATE = "2026-11-23"


def rebrand(text: str) -> str:
    """將曜衡品牌與 YH 料號／系統代號統一轉換為岳澄與 YC。"""
    text = text.replace("曜衡感測股份有限公司", "岳澄感測股份有限公司")
    text = text.replace("曜衡感測", "岳澄感測")
    text = text.replace("曜衡 e 簽", "岳澄 e 簽")
    text = text.replace("曜衡服務台", "岳澄服務台")
    text = text.replace("曜衡", "岳澄")
    text = re.sub(r"\bYH-", "YC-", text)
    # 去掉原 frontmatter，改由統一規格 frontmatter 包裝
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            text = text[end + 5 :].lstrip()
    return text.strip()


def wrap_frontmatter(
    title: str,
    wiki_type: str,
    sources: list[str],
    body: str,
    compiled_date: str = COMPILED_DATE,
) -> str:
    src_str = ", ".join(sources)
    header = (
        f"---\ntitle: {title}\nwiki_type: {wiki_type}\ncompiled_date: {compiled_date}\nsources: [{src_str}]\n---\n\n"
    )
    return header + body.strip() + "\n"


def build_expenses_page(csv_path: Path) -> str:
    with open(csv_path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    yearly: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    monthly_2026: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
    depts_order: list[str] = []
    accts_order: list[str] = []

    for r in rows:
        month = r["month"]
        year = month[:4]
        dept = r["dept_name"]
        acct = r["account_name"]
        amt = int(r["amount_twd"])
        if dept not in depts_order:
            depts_order.append(dept)
        if acct not in accts_order:
            accts_order.append(acct)
        yearly[year][dept][acct] += amt
        if year == "2026":
            monthly_2026[month].append((dept, acct, amt))

    lines = [
        "# ERP 部門費用月報與年度彙整",
        "",
        (
            f"> 整理基準日：{COMPILED_DATE}｜資料來源：ERP 費用月報表"
            "（`expenses_monthly.csv`，涵蓋 2025 全年及 2026 年 1–10 月）"
        ),
        "",
        "## 2026 年 1–10 月各部門累計費用總覽（新台幣元）",
        "",
    ]
    for dept in depts_order:
        d_map = yearly["2026"][dept]
        total = sum(d_map.values())
        travel = d_map.get("差旅費", 0)
        salary = d_map.get("薪資費用", 0)
        lines.append(
            f"- **{dept}**：2026 年 1–10 月費用合計 **{total:,} 元**"
            f"（其中薪資費用 {salary:,} 元、差旅費累計 {travel:,} 元）。"
        )

    lines += [
        "",
        "## 2026 年各月份各部門差旅費明細（新台幣元）",
        "",
        "| 月份 | " + " | ".join(depts_order) + " |",
        "|---|" + "|".join(["---:"] * len(depts_order)) + "|",
    ]
    for month in sorted(monthly_2026):
        m_travel = {d: a for d, ac, a in monthly_2026[month] if ac == "差旅費"}
        cells = [f"{m_travel.get(d, 0):,}" for d in depts_order]
        lines.append(f"| {month} | " + " | ".join(cells) + " |")

    lines += ["", "## 2026 年各月份重要科目逐筆摘要", ""]
    for month in sorted(monthly_2026):
        parts = [
            f"{dept}{acct} {amt:,} 元"
            for dept, acct, amt in monthly_2026[month]
            if acct in ("差旅費", "研發材料費", "訓練費", "交際費")
        ]
        lines.append(f"- **{month}**：" + "；".join(parts) + "。")

    return wrap_frontmatter(
        "ERP 部門費用月報與年度彙整",
        "erp_summary",
        ["expenses_monthly.csv", "REG-003", "REG-008"],
        "\n".join(lines),
    )


def build_sales_page(csv_path: Path) -> str:
    with open(csv_path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    def to_q(month: str) -> str:
        y, m = month.split("-")
        q = (int(m) - 1) // 3 + 1
        return f"{y} Q{q}"

    q_line_region: dict[tuple[str, str, str, str], int] = defaultdict(int)
    q_totals: dict[str, int] = defaultdict(int)
    y_totals: dict[str, int] = defaultdict(int)
    quarters: list[str] = []

    for r in rows:
        q = to_q(r["month"])
        if q not in quarters:
            quarters.append(q)
        code = r["product_line"]
        name = r["product_line_name"]
        region = r["region"]
        rev = int(r["revenue_twd"])
        q_line_region[(q, code, name, region)] += rev
        q_totals[q] += rev
        y_totals[r["month"][:4]] += rev

    lines = [
        "# ERP 營收年度與季度彙整",
        "",
        (
            f"> 整理基準日：{COMPILED_DATE}｜資料來源：ERP 月營收報表"
            "（`sales_monthly.csv`，2025 全年及 2026 年 1–10 月，其中 2026 Q4 僅含 10 月）"
        ),
        "",
        "## 年度營收合計",
        f"- **2025 年全年總營收**：**{y_totals['2025']:,} 元**",
        f"- **2026 年 1–10 月累計總營收**：**{y_totals['2026']:,} 元**",
        "",
        "## 各季度產品線 × 國內／海外營收明細（新台幣元）",
        "",
    ]

    product_lines = [
        ("GW", "資料閘道器"),
        ("TH", "溫濕度感測器"),
        ("PS", "壓力感測器"),
        ("PE", "光電感測器"),
        ("VB", "振動感測器"),
        ("AC", "配件與耗材"),
    ]
    for q in quarters:
        lines.append(f"### {q}（全產品線季度總營收：{q_totals[q]:,} 元）")
        for code, name in product_lines:
            dom = q_line_region.get((q, code, name, "國內"), 0)
            ovs = q_line_region.get((q, code, name, "海外"), 0)
            sub = dom + ovs
            lines.append(
                f"- **{q} {name}（{code}）**：合計 **{sub:,} 元**（國內營收 **{dom:,} 元**、海外營收 **{ovs:,} 元**）。"
            )
        lines.append("")

    return wrap_frontmatter(
        "ERP 營收年度與季度彙整",
        "erp_summary",
        ["sales_monthly.csv"],
        "\n".join(lines),
    )


def build_inventory_page(csv_path: Path) -> str:
    with open(csv_path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    by_sku: dict[str, dict] = {}
    below_list: list[str] = []
    for r in rows:
        sku = rebrand(r["sku"])
        pname = rebrand(r["product_name"])
        wh = r["warehouse_name"]
        qty = int(r["on_hand_qty"])
        safe = int(r["safety_stock"])
        flag = r["below_safety"]
        entry = by_sku.setdefault(sku, {"name": pname, "wh": {}, "safe": {}, "flag": []})
        entry["wh"][wh] = qty
        entry["safe"][wh] = safe
        if flag not in ("否", ""):
            entry["flag"].append(f"{wh}：{flag}（現有 {qty} 個／安全庫存 {safe} 個）")
            if "停產" not in flag:
                below_list.append(f"{sku}（{wh}現有 {qty} 個，低於安全庫存 {safe} 個）")

    lines = [
        "# ERP 庫存快照彙整（2026-10-31）",
        "",
        f"> 整理基準日：{COMPILED_DATE}｜快照基準日：2026-10-31｜資料來源：ERP 庫存快照（`inventory_snapshot.csv`）",
        "",
        "## 低於安全庫存警示彙整",
        f"- 截至 2026-10-31，低於安全庫存且需補貨之品項共 **{len(below_list)} 項**：" + "；".join(below_list) + "。",
        "",
        "## 各料號土城總倉與台中倉庫存數量明細",
        "",
    ]
    for sku, info in by_sku.items():
        tc = info["wh"].get("土城總倉")
        tcg = info["wh"].get("台中倉")
        tc_str = f"土城總倉 {tc} 個" if tc is not None else "土城總倉無設倉"
        tcg_str = f"台中倉 {tcg} 個" if tcg is not None else "台中倉無庫存（配件集中土城總倉）"
        note = f"（{'；'.join(info['flag'])}）" if info["flag"] else ""
        lines.append(f"- **{sku}（{info['name']}）**：{tc_str}、**{tcg_str}**{note}。")

    return wrap_frontmatter(
        "ERP 庫存快照彙整（2026-10-31）",
        "erp_summary",
        ["inventory_snapshot.csv", "CS-KB-018"],
        "\n".join(lines),
    )


def build_tickets_page(csv_path: Path) -> str:
    with open(csv_path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    by_year_level: dict[str, Counter] = defaultdict(Counter)
    by_customer = Counter()
    a_tickets_by_year: dict[str, list[dict]] = defaultdict(list)
    open_tickets: list[dict] = []

    for r in rows:
        year = r["opened_date"][:4]
        lvl = r["level"].strip()
        cust = rebrand(r["customer"])
        by_year_level[year][lvl] += 1
        by_customer[cust] += 1
        if lvl == "A":
            a_tickets_by_year[year].append(r)
        if not r["closed_date"].strip():
            open_tickets.append(r)

    a_2026 = a_tickets_by_year["2026"]
    a_2026_custs = sorted({rebrand(r["customer"]) for r in a_2026})

    lines = [
        "# 客服客訴案件統計與 A 級案件明細彙整",
        "",
        (
            f"> 整理基準日：{COMPILED_DATE}｜資料來源：客服案件紀錄表"
            f"（`tickets.csv`，2025-01 至 2026-10 共 {len(rows)} 件）"
        ),
        "",
        "## 2026 年度客訴等級統計與 A 級客訴清單",
        (
            f"- **2026 年（截至 10 月底）客訴總件數**：共 **{sum(by_year_level['2026'].values())} 件**"
            f"（其中 **A 級客訴 {by_year_level['2026']['A']} 件**、"
            f"B 級 {by_year_level['2026']['B']} 件、C 級 {by_year_level['2026']['C']} 件）。"
        ),
        f"- **2026 年 A 級客訴客戶**：共 **{len(a_2026)} 件**，客戶皆為 **{'、'.join(a_2026_custs)}**：",
    ]
    for r in a_2026:
        sku = rebrand(r["product_sku"])
        res = rebrand(r["resolution"])
        lines.append(
            f"  1. **{r['ticket_id']}**（開單日 {r['opened_date']}，結案日 {r['closed_date']}）："
            f"客戶 **{rebrand(r['customer'])}**，產品 `{sku}`，類別「{r['category']}」，"
            f"處理人 {r['handled_by']}。摘要：{res}"
        )

    lines += [
        "",
        "## 2025 年度與跨年度累計統計",
        (
            f"- **2025 年全年客訴**：共 {sum(by_year_level['2025'].values())} 件"
            f"（A 級 {by_year_level['2025']['A']} 件、"
            f"B 級 {by_year_level['2025']['B']} 件、C 級 {by_year_level['2025']['C']} 件）。"
        ),
        "- **2025–2026 累計案件數前五名客戶**："
        + "、".join(f"{c} {n} 件" for c, n in by_customer.most_common(5))
        + "。",
    ]
    if open_tickets:
        lines.append(
            "- **目前未結案案件**："
            + "、".join(
                f"{r['ticket_id']}（{rebrand(r['customer'])}，{rebrand(r['product_sku'])}，{r['category']}）"
                for r in open_tickets
            )
            + "。"
        )

    return wrap_frontmatter(
        "客服客訴案件統計與 A 級案件明細彙整",
        "erp_summary",
        ["tickets.csv", "CS-KB-010", "ANN-2026-024"],
        "\n".join(lines),
    )


def main() -> None:
    PAGES_OUT.mkdir(parents=True, exist_ok=True)
    catalog: list[tuple[str, str, str, list[str]]] = []

    # 1. 第四週 384 份知識庫主題頁（7 篇）
    agent_specs = [
        (
            "travel-and-lodging.md",
            "wiki-travel-and-lodging.md",
            "國內出差住宿上限與日支費彙整",
            ["REG-003", "ANN-2026-018", "ANN-2026-016"],
        ),
        (
            "personnel-and-org-changes.md",
            "wiki-personnel-and-org-changes.md",
            "人事與組織異動彙整",
            ["ORG-001", "ORG-003", "ANN-2026-024"],
        ),
        ("remote-work.md", "wiki-remote-work.md", "遠距工作規定彙整", ["ANN-2026-019"]),
        (
            "overtime-meal-allowance.md",
            "wiki-overtime-meal-allowance.md",
            "加班誤餐費規定彙整",
            ["REG-005", "ANN-2026-031"],
        ),
        (
            "customer-service-hotline.md",
            "wiki-customer-service-hotline.md",
            "客服專線服務時間與客訴時限彙整",
            ["ANN-2026-043", "ANN-2026-024", "CS-KB-010"],
        ),
        ("projects-status.md", "wiki-projects-status.md", "各專案現況與預算花費彙整", ["PRJ-A", "PRJ-B", "PRJ-C"]),
        ("parking.md", "wiki-parking.md", "員工汽機車停車位申請與抽籤彙整", ["ANN-2026-038"]),
    ]
    for src_name, dst_name, title, sources in agent_specs:
        src_path = G05_AGENT_WIKI / src_name
        if not src_path.exists():
            continue
        body = rebrand(src_path.read_text(encoding="utf-8"))
        (PAGES_OUT / dst_name).write_text(wrap_frontmatter(title, "topic", sources, body), encoding="utf-8")
        catalog.append((dst_name, title, "topic", sources))

    # 2. 第三週跨文件流程與制度整合主題頁（7 篇）
    hybrid_specs = [
        (
            "procurement-and-approval.md",
            "wiki-procurement-and-approval.md",
            "採購與簽核門檻彙整",
            ["REG-007", "APV-001", "APV-003"],
        ),
        (
            "leave-and-delegation.md",
            "wiki-leave-and-delegation.md",
            "請假簽核與申請期限彙整",
            ["REG-002", "APV-002", "ORG-003"],
        ),
        (
            "warranty-policy.md",
            "wiki-warranty-policy.md",
            "產品保固政策與防爆型保固彙整",
            ["CS-KB-001", "CS-KB-009", "LEG-001"],
        ),
        (
            "shipping-and-stocktake.md",
            "wiki-shipping-and-stocktake.md",
            "出貨規則與季度盤點停止出貨日彙整",
            ["CAL-001", "CS-KB-018", "FAQ-003"],
        ),
        ("contracts-sales.md", "wiki-contracts-sales.md", "標準銷售合約付款與逾期違約金彙整", ["LEG-001", "LEG-006"]),
        ("contracts-purchase.md", "wiki-contracts-purchase.md", "供應商採購合約付款條件彙整", ["LEG-003", "LEG-006"]),
        (
            "contacts-and-extensions.md",
            "wiki-contacts-and-extensions.md",
            "職務代理與全公司分機彙整",
            ["ORG-003", "ORG-001"],
        ),
    ]
    for src_name, dst_name, title, sources in hybrid_specs:
        src_path = G05_HYBRID_WIKI / src_name
        if not src_path.exists():
            continue
        body = rebrand(src_path.read_text(encoding="utf-8"))
        # 把採購門檻表裡的「上列 →」展開成完整簽核鏈，避免 4B 小模型漏讀前段關卡
        body = body.replace(
            "| 30 萬元以上、未滿 100 萬元 | 上列 → 財務部經理 → 總經理 |",
            "| 30 萬元以上、未滿 100 萬元 | 申請人 → 部門主管 → 採購部經理 → 營運副總 → 財務部經理 → 總經理 |",
        ).replace(
            "| 100 萬元以上 | 上列 → 董事長 |",
            "| 100 萬元以上 | 申請人 → 部門主管 → 採購部經理 → 營運副總 → 財務部經理 → 總經理 → 董事長 |",
        )
        (PAGES_OUT / dst_name).write_text(wrap_frontmatter(title, "topic", sources, body), encoding="utf-8")
        catalog.append((dst_name, title, "topic", sources))

    # 3. 程式計算之 ERP 與客服統計摘要頁（4 篇）
    erp_dir = G05_HYBRID_KB / "erp"
    cs_dir = G05_HYBRID_KB / "customer-service"
    erp_builders = [
        (
            "wiki-erp-expenses.md",
            "ERP 部門費用月報與年度彙整",
            ["expenses_monthly.csv", "REG-003", "REG-008"],
            build_expenses_page(erp_dir / "expenses_monthly.csv"),
        ),
        (
            "wiki-erp-sales.md",
            "ERP 營收年度與季度彙整",
            ["sales_monthly.csv"],
            build_sales_page(erp_dir / "sales_monthly.csv"),
        ),
        (
            "wiki-erp-inventory.md",
            "ERP 庫存快照彙整（2026-10-31）",
            ["inventory_snapshot.csv", "CS-KB-018"],
            build_inventory_page(erp_dir / "inventory_snapshot.csv"),
        ),
        (
            "wiki-erp-tickets.md",
            "客服客訴案件統計與 A 級案件明細彙整",
            ["tickets.csv", "CS-KB-010", "ANN-2026-024"],
            build_tickets_page(cs_dir / "tickets.csv"),
        ),
    ]
    for dst_name, title, sources, content in erp_builders:
        (PAGES_OUT / dst_name).write_text(content, encoding="utf-8")
        catalog.append((dst_name, title, "erp_summary", sources))

    # 4. 寫出 Wiki 總目錄 index.md
    idx_lines = [
        "# 岳澄感測 企業知識庫 Wiki 與 ERP 統計總目錄",
        "",
        (
            f"> 整理基準日：{COMPILED_DATE}｜架構定位：雙層 Hybrid 上層知識頁"
            "（跨文件制度整合＋程式預先計算之 ERP 統計摘要）。"
        ),
        "> 若資料庫中有生效日晚於整理基準日之一手正式公告（Delta Override），系統自動以最新一手公告覆蓋本層舊數值。",
        "",
        "| 檔名 | 類型 | 主題 | 原始依據 |",
        "|---|---|---|---|",
    ]
    for dst_name, title, wtype, sources in catalog:
        label = "ERP 統計摘要" if wtype == "erp_summary" else "Wiki 主題彙整"
        idx_lines.append(f"| `pages/{dst_name}` | {label} | {title} | {', '.join(sources)} |")

    (OUT / "index.md").write_text("\n".join(idx_lines) + "\n", encoding="utf-8")
    print(f"已產生 {len(catalog)} 篇岳澄 Wiki 與 ERP 摘要頁於 {OUT}")


if __name__ == "__main__":
    main()
