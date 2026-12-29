# 第三方聲明

## 執行期依賴

前端與後端的執行期依賴皆透過套件管理器安裝，各自的授權條款隨套件發佈：

- Python：見 [`pyproject.toml`](pyproject.toml) 與 [`uv.lock`](uv.lock)
- 前端：見 [`web/package.json`](web/package.json) 與 [`web/package-lock.json`](web/package-lock.json)

## 介面設計參考

以下前端元件在互動設計與版面上參考了開源專案（皆為 MIT 授權），程式碼為本專案自行撰寫，未複製原始碼：

| 本專案元件 | 參考專案 |
| --- | --- |
| `web/src/components/ai/prompt-input.tsx`、`prompt-suggestion.tsx` | [Prompt Kit](https://www.prompt-kit.com/) |
| `web/src/components/ai/composer-bar.tsx`、`search-progress.tsx`、`trace-inspector.tsx` | Agent Elements |
| `web/src/components/ui/resizable.tsx` | [ReUI](https://reui.io/) |
| `web/src/components/ui/sidebar-shell.tsx` | [shadcn/ui](https://ui.shadcn.com/) |
| `web/src/components/ui/version-timeline.tsx` | [shadcnui-blocks](https://shadcnui-blocks.com/) |
