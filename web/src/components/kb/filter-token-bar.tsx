// FilterTokenBar：文件庫的副檔名篩選與排序方式切換列。

import { ArrowUpDown, FileType } from "lucide-react";
import { cn } from "@/lib/utils";
import type { KbExtFilter, KbSortMode } from "@/hooks/useDocQa";

export interface FilterTokenBarProps {
  extFilter: KbExtFilter;
  onExtFilterChange: (next: KbExtFilter) => void;
  sortMode: KbSortMode;
  onSortModeChange: (next: KbSortMode) => void;
}

const EXT_OPTIONS: { value: KbExtFilter; label: string }[] = [
  { value: "all", label: "全部格式" },
  { value: ".pdf", label: ".pdf" },
  { value: ".md", label: ".md" },
  { value: ".txt", label: ".txt" },
];

const SORT_OPTIONS: { value: KbSortMode; label: string }[] = [
  { value: "default", label: "預設匯入序" },
  { value: "date_desc", label: "生效日新到舊" },
  { value: "family", label: "依規範家族分組" },
];

export function FilterTokenBar({
  extFilter,
  onExtFilterChange,
  sortMode,
  onSortModeChange,
}: FilterTokenBarProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
      {/* 依副檔名篩選 */}
      <div
        className="flex flex-wrap items-center gap-1"
        role="group"
        aria-label="依檔案格式篩選"
      >
        <span className="inline-flex items-center gap-1 text-muted-foreground mr-0.5">
          <FileType className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
        {EXT_OPTIONS.map((opt) => {
          const active = extFilter === opt.value;
          return (
            <button
              key={opt.value}
              type="button"
              aria-pressed={active}
              onClick={() => onExtFilterChange(opt.value)}
              className={cn(
                "min-h-[28px] rounded-md border px-2 py-0.5 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                active
                  ? "border-primary/50 bg-secondary text-secondary-foreground"
                  : "border-transparent bg-transparent text-muted-foreground hover:bg-muted hover:text-foreground"
              )}
            >
              {opt.label}
            </button>
          );
        })}
      </div>

      {/* 排序方式選單 */}
      <label className="inline-flex items-center gap-1.5 text-muted-foreground">
        <ArrowUpDown className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span className="sr-only">排序方式</span>
        <select
          value={sortMode}
          onChange={(e) => onSortModeChange(e.target.value as KbSortMode)}
          aria-label="文件排序方式"
          className="min-h-[28px] rounded-md border border-border bg-card px-2 py-0.5 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
