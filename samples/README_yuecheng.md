# 岳澄感測 384 份模擬企業知識庫

公司「岳澄感測股份有限公司」與所有內容、人名、文號、料號皆為虛構。

## 檔案分佈（共 384 份：376 份 MD ＋ 8 份多頁 PDF）

`samples/yuecheng/` 涵蓋 14 個子資料夾（`product-specs`、`announcements`、`projects`、`meetings`、`emails`、`service-bulletins`、`legal`、`customer-service`、`regulations`、`approval`、`faq`、`org`、`repair`、`calendar`），內含：

- **8 份多頁正式規章與政策 PDF**：
  - `regulations/travel-expense-2024.pdf`（已廢止）與 `regulations/travel-expense-2026.pdf`（現行）
  - `regulations/leave.pdf`、`regulations/overtime.pdf`、`regulations/expense-reimbursement.pdf`、`regulations/information-security.pdf`
  - `customer-service/kb-warranty-policy-2025.pdf`（已廢止）與 `customer-service/kb-warranty-policy.pdf`（現行）
- **376 份 Markdown 文件**：產品規格書（`YC-*` 系列）、正式公告（含撤回、更正、修正鏈）、技術通報（含同日同名矛盾公告）、組織權責、FAQ、法務合約、往來信件與會議紀錄（含 45 份草案／提案與 1 份預定行事曆）。

評測題在 `eval/questions_yuecheng.json`（24 題）。

## 現場展示高潮（拖曳匯入公告）

展示前確認 `samples/live-demo/公告_差旅日支費調整.pdf` 尚未匯入（可用 `uv run python -m docqa yuecheng --reset` 重置）：

1. 問：**「國內出差一天的日支費是多少？」** → 現行 800 元。
2. 現場將 `samples/live-demo/公告_差旅日支費調整.pdf` 拖入左欄（生效日 2026-12-28，修正《差旅費用辦法》第 6 條）。
3. 按「開始新對話」，再問同一句 → 立即改答 **1,000 元**，並以「版本差異」列出原本 800 元與該修正公告。
