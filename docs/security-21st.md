# 21st 元件擷取與資安審查紀錄（`vendor-21st/`）

- **審查日期**：2026-12-29
- **掃描對象**：`/Users/yen/Desktop/北科AI後端開發/doc-qa/vendor-21st`（共 12 項 MIT 授權元件）
- **自動化掃描指令**：`python3 /Users/yen/.claude/skills/secteam/secteam.py scan "/Users/yen/Desktop/北科AI後端開發/doc-qa/vendor-21st"`
- **自動化掃描結果**：結束碼 `0` — 發現 `0` 項，待處理 `0` 項，誤報 `0` 項（感測器：`gitleaks 8.30.1` ok、`semgrep 1.190.0` ok、`trivy 0.77.0` ok、`osv 2.8.1` ok、`guarddog 3.2.0` ok；`agentcfg`、`injection`、`scorecard` 略過）。報告路徑：`vendor-21st/.secteam/report.md`。
- **未標示授權元件處理原則**：規格書第 #5（Status Chip Filter）、#6（Multi-File Upload）、#13（Inline Citation Pill & Carousel）、#14（Sources Summary Bar）未於 21st 標示授權，**未抓取原始碼至 `vendor-21st/`**，皆依規格書契約自研實作。

## 手動靜態安全檢查範圍

針對 `vendor-21st/*/*.tsx` 全數檔案執行靜態搜尋，檢查項目包含：
- 動態程式執行：`eval(`、`new Function`、動態 `import(`
- 網路與資料外傳：`fetch(`、`XMLHttpRequest`、`WebSocket`、`sendBeacon`、`window.open`
- DOM XSS / 注入：`innerHTML`、`dangerouslySetInnerHTML`、`document.head.appendChild`
- 本機儲存與 Cookie：`document.cookie`、`localStorage`、`sessionStorage`
- 外部資源與 Next.js 耦合：`https://` / `http://` 外部圖片與 CDN 字型、`next/*`

## 逐元件審查結論

| # | 資料夾 | 授權 | 依賴套件 | 靜態檢查結果 | 審查結論與移植注意事項 |
| --- | --- | --- | --- | --- | --- |
| 1 | `shadcn__sidebar` | MIT License | `lucide-react`, `@radix-ui/react-slot`, `class-variance-authority` | `Component.tsx:87` 使用 `document.cookie` 儲存收合狀態；無危險 API 或外部連線 | **通過**。移植為 `web/src/components/ui/sidebar-shell.tsx` 時改由受控 Props（`leftOpen`/`rightOpen`）與 `@radix-ui/react-dialog` 實作抽屜，不寫入 cookie。 |
| 2 | `sean0205__resizable` | MIT License | `lucide-react`, `react-resizable-panels` | 0 項命中 | **通過**。無任何危險 API、外部資源或狀態外洩；可直接封裝 `react-resizable-panels` 至 `web/src/components/ui/resizable.tsx`。 |
| 3 | `laziekiki__filter-token-bar` | MIT License | `framer-motion` | `Usage.tsx:108,113` 範例資料含外部頭像網址 `https://api.dicebear.com/9.x/notionists/svg...`；`Component.tsx` 0 項命中 | **通過（移除範例外部圖）**。`Component.tsx` 本體乾淨；移植至 `kb/filter-token-bar.tsx` 時嚴禁使用 `Usage.tsx` 的外部頭像 URL。 |
| 4 | `kuratlielia__filter-toolbar` | MIT License (Copyright 2026 Elia Kuratli) | `motion`, `lucide-react` | 0 項命中 | **通過**。`Component.tsx` 與 `Usage.tsx` 皆無網路請求、無外部圖示/字型、無危險 DOM API。 |
| 5 | `ibelick__prompt-suggestion` | MIT License | `class-variance-authority`, `lucide-react` | 0 項命中 | **通過**。純 React/Tailwind 按鈕與關鍵字高亮元件，無任何危險 API；移植至 `web/src/components/ai/prompt-suggestion.tsx` 時以純文字節點渲染。 |
| 6 | `ibelick__prompt-input` | MIT License | `lucide-react` | 0 項命中 | **通過**。純受控 `<textarea>` 與工具列插槽，無危險 API；移植至 `web/src/components/ai/prompt-input.tsx` 時補上 IME 組字保護 `!e.nativeEvent.isComposing`。 |
| 7 | `21st__input-bar` | MIT License | `clsx`, `tailwind-merge` | `Component.tsx:186` 含預覽圖 `<img src={url}>`（僅供呼叫端傳入 URL） | **通過**。無內建外部網址與危險 API；移植至 `web/src/components/ai/composer-bar.tsx` 時改渲染「前文脈絡膠囊 Context Pills」與 Lucide 圖示，不使用外部圖片。 |
| 8 | `21st__search-tool` | MIT License | `clsx`, `tailwind-merge`, `@tabler/icons-react` | `Component.tsx:43` 透過 `document.head.appendChild(el)` 寫入 `el.textContent` 動畫樣式 | **通過（移植改用 CSS/Tailwind）**。原碼用 `textContent` 非 `innerHTML` 無 XSS；移植至 `web/src/components/ai/search-progress.tsx` 時直接用 Tailwind 動畫與 `prefers-reduced-motion` 相容類別，不手動操作 `document.head`。 |
| 9 | `21st__thinking-tool` | MIT License | `clsx`, `tailwind-merge`, `@tabler/icons-react` | `Component.tsx:43` 同上寫入 `el.textContent` 樣式 | **通過（移植改用 CSS/Tailwind）**。無危險 API 與外部連線；移植至 `web/src/components/ai/trace-inspector.tsx` 時以原生折疊/Tailwind 呈現結構化 RRF 查核表與耗時條。 |
| 10 | `rmahammad__source-citation-rail` | MIT License (Copyright 2026 Mahammad Rustamov) | `motion` | `Usage.tsx:16,27` 僅範例資料字串含 `https://example.dev/streaming`、`https://example.org/citations-study`；`Component.tsx` 0 項命中 | **通過**。`Component.tsx` 無任何外部連線或危險 API；範例 URL 僅存在於測試假資料 `Usage.tsx`，不帶入正式碼。 |
| 11 | `extend__bounding-box-citations` | MIT License | `@pierre/diffs`, `@hugeicons/react`, `@glideapps/glide-data-grid`, `@hugeicons/core-free-icons` | 0 項命中 | **通過（僅備查不裝重型依賴）**。原始碼本身無惡意行為；依規格書決議不安裝 `@glideapps/glide-data-grid`、`@pierre/diffs`、`@hugeicons/*`，由專案自行實作輕量原文/PDF 檢視與 Diff。 |
| 12 | `shadcnui-blocks__timeline-01` | MIT License | `lucide-react` | 0 項命中 | **通過**。純靜態結構化時間軸佈局，無危險 API 或外部資源；移植至 `web/src/components/ui/version-timeline.tsx`。 |
