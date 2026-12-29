// StatusChips：左欄文件狀態分類膠囊列（全部／現行有效／改版／撤回草案／Wiki／待補日期）與各類件數。
import { cn } from "@/lib/utils";
import type { KbStatusFilter } from "@/hooks/useDocQa";

export interface StatusChipsProps {
  value: KbStatusFilter;
  onChange: (next: KbStatusFilter) => void;
  counts: Record<KbStatusFilter, number>;
}

const CHIP_ITEMS: { key: KbStatusFilter; label: string; title: string }[] = [
  { key: "all", label: "全部", title: "顯示所有已匯入文件" },
  { key: "active", label: "現行有效", title: "目前可直接採納之有效規範" },
  {
    key: "amended",
    label: "改版／修改公告",
    title: "含修改公告、被修改或已被取代之舊版文件",
  },
  {
    key: "inactive",
    label: "撤回／草案／未生效",
    title: "已廢止、被撤回、草案或尚未生效之文件",
  },
  {
    key: "wiki",
    label: "Wiki／ERP 彙整",
    title: "雙層 Hybrid 上層：LLM Wiki 主題彙整頁與 ERP 程式統計摘要頁",
  },
  { key: "no_date", label: "待補日期", title: "尚未填寫生效日或公告日的文件" },
];

export function StatusChips({ value, onChange, counts }: StatusChipsProps) {
  return (
    <div
      className="flex flex-wrap gap-1.5"
      role="radiogroup"
      aria-label="文件狀態分類篩選"
    >
      {CHIP_ITEMS.filter((item) => item.key !== "wiki" || (counts.wiki ?? 0) > 0).map((item) => {
        const selected = value === item.key;
        const count = counts[item.key] ?? 0;
        const isWarn = item.key === "no_date" && count > 0;
        return (
          <button
            key={item.key}
            type="button"
            role="radio"
            aria-checked={selected}
            title={item.title}
            onClick={() => onChange(item.key)}
            className={cn(
              "inline-flex min-h-[28px] items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
              selected
                ? "border-primary bg-primary text-primary-foreground shadow-sm"
                : "border-border bg-card text-foreground hover:bg-accent hover:text-accent-foreground"
            )}
          >
            <span>{item.label}</span>
            <span
              className={cn(
                "tabular-nums rounded-full px-1.5 py-0 text-[11px] leading-4",
                selected
                  ? "bg-primary-foreground/20 text-primary-foreground"
                  : isWarn
                    ? "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                    : "bg-muted text-muted-foreground"
              )}
            >
              {count}
            </span>
          </button>
        );
      })}
    </div>
  );
}
