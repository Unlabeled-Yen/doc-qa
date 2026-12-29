// FilterToolbar：列出目前生效中的篩選條件，可逐項或一次全部清除。

import { X } from "lucide-react";
import type {
  KbExtFilter,
  KbSortMode,
  KbStatusFilter,
} from "@/hooks/useDocQa";

export interface FilterToolbarProps {
  keyword: string;
  onClearKeyword: () => void;
  statusFilter: KbStatusFilter;
  onClearStatus: () => void;
  extFilter: KbExtFilter;
  onClearExt: () => void;
  sortMode: KbSortMode;
  onClearSort: () => void;
  focusDocIds: number[] | null;
  onClearFocusDocs: () => void;
  onClearAll: () => void;
  shownCount: number;
  totalCount: number;
}

const STATUS_LABELS: Record<KbStatusFilter, string> = {
  all: "全部",
  active: "現行有效",
  amended: "改版／修改公告",
  inactive: "撤回／草案／未生效",
  no_date: "待補日期",
  wiki: "Wiki／ERP 彙整",
};

const SORT_LABELS: Record<KbSortMode, string> = {
  default: "預設匯入序",
  date_desc: "生效日新到舊",
  family: "依規範家族分組",
};

export function FilterToolbar({
  keyword,
  onClearKeyword,
  statusFilter,
  onClearStatus,
  extFilter,
  onClearExt,
  sortMode,
  onClearSort,
  focusDocIds,
  onClearFocusDocs,
  onClearAll,
  shownCount,
  totalCount,
}: FilterToolbarProps) {
  const tokens: { key: string; label: string; onRemove: () => void }[] = [];

  if (focusDocIds && focusDocIds.length > 0) {
    tokens.push({
      key: "focus",
      label: `指定比對文件（${focusDocIds.length} 份）`,
      onRemove: onClearFocusDocs,
    });
  }
  if (keyword.trim()) {
    tokens.push({
      key: "kw",
      label: `關鍵字：${keyword.trim()}`,
      onRemove: onClearKeyword,
    });
  }
  if (statusFilter !== "all") {
    tokens.push({
      key: "status",
      label: `狀態：${STATUS_LABELS[statusFilter]}`,
      onRemove: onClearStatus,
    });
  }
  if (extFilter !== "all") {
    tokens.push({
      key: "ext",
      label: `格式：${extFilter}`,
      onRemove: onClearExt,
    });
  }
  if (sortMode !== "default") {
    tokens.push({
      key: "sort",
      label: `排序：${SORT_LABELS[sortMode]}`,
      onRemove: onClearSort,
    });
  }

  if (tokens.length === 0) return null;

  return (
    <div
      className="flex flex-wrap items-center gap-1.5 rounded-md border border-border bg-muted/40 px-2.5 py-1.5 text-xs"
      aria-label="已套用篩選條件"
    >
      <span className="tabular-nums text-muted-foreground mr-1">
        符合 {shownCount} / {totalCount} 份
      </span>
      {tokens.map((t) => (
        <button
          key={t.key}
          type="button"
          onClick={t.onRemove}
          aria-label={`移除條件 ${t.label}`}
          className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-border bg-card px-2 py-0.5 text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="max-w-[140px] truncate">{t.label}</span>
          <X className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
        </button>
      ))}
      <button
        type="button"
        onClick={onClearAll}
        className="ml-auto min-h-[28px] rounded px-2 py-0.5 font-medium text-primary hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        全部清除
      </button>
    </div>
  );
}
