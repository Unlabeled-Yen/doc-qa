/**
 * VersionTimeline：文件版本演進時間軸，以狀態徽章標示現行／已撤回／已被取代，點擊節點可開啟對應文件。
 * 介面設計參考：shadcnui-blocks（shadcnui-blocks.com）（MIT），見 THIRD_PARTY_NOTICES.md
 */

import * as React from "react";
import {
  Ban,
  Calendar,
  CheckCircle2,
  FileText,
  GitCommitHorizontal,
  History,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { VersionTimelineProps } from "@/types/api";

interface StatusMeta {
  kind: "active" | "revoked" | "transition";
  badgeClass: string;
  dotClass: string;
  titleClass: string;
  icon: React.ReactNode;
}

function getStatusMeta(status: string): StatusMeta {
  const s = status.trim();
  if (s === "現行" || s.includes("現行")) {
    return {
      kind: "active",
      badgeClass:
        "bg-[#dcefe3] text-[#175232] border-[#b7dfc6] dark:bg-emerald-950/70 dark:text-emerald-200 dark:border-emerald-800",
      dotClass: "border-emerald-600 bg-emerald-500 dark:border-emerald-400 dark:bg-emerald-400",
      titleClass: "text-foreground",
      icon: <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />,
    };
  }
  if (s === "已撤回" || s.includes("撤回") || s.includes("作廢")) {
    return {
      kind: "revoked",
      badgeClass:
        "bg-red-100 text-red-800 border-red-200 line-through dark:bg-red-950/70 dark:text-red-200 dark:border-red-800",
      dotClass: "border-red-600 bg-red-500 dark:border-red-400 dark:bg-red-400",
      titleClass: "line-through text-muted-foreground",
      icon: <Ban className="h-3.5 w-3.5" aria-hidden="true" />,
    };
  }
  return {
    kind: "transition",
    badgeClass:
      "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800/80 dark:text-slate-200 dark:border-slate-700",
    dotClass: "border-sky-600 bg-background dark:border-sky-400",
    titleClass: "text-foreground/90",
    icon: <History className="h-3.5 w-3.5" aria-hidden="true" />,
  };
}

export function VersionTimeline({
  items,
  onSelectDocument,
}: VersionTimelineProps) {
  if (items.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-muted/30 p-4 text-center text-xs text-muted-foreground">
        尚無版本演進節點紀錄
      </div>
    );
  }

  return (
    <div className="relative ml-2.5 py-1">
      <div
        aria-hidden="true"
        className="absolute bottom-2 left-0 top-3 border-l-2 border-border"
      />

      <ol className="space-y-5">
        {items.map((item) => {
          const meta = getStatusMeta(item.status);
          const clickable = Boolean(onSelectDocument && item.filename);

          return (
            <li
              key={`${item.filename}-${item.date}-${item.event}`}
              className="relative pl-7"
            >
              <span
                aria-hidden="true"
                className={cn(
                  "absolute left-0 top-2.5 h-3 w-3 -translate-x-1/2 rounded-full border-2 ring-4 ring-background",
                  meta.dotClass,
                )}
              />

              <div className="rounded-lg border border-border bg-card p-3 shadow-xs transition-colors hover:border-primary/40">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground tabular-nums">
                    <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{item.date || "日期未標示"}</span>
                  </div>

                  <span
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold",
                      meta.badgeClass,
                    )}
                  >
                    {meta.icon}
                    <span>{item.status || "狀態未標示"}</span>
                  </span>
                </div>

                <div className="mt-2">
                  {clickable ? (
                    <button
                      type="button"
                      onClick={() => onSelectDocument?.(item.filename)}
                      aria-label={`檢視文件 ${item.title || item.filename}`}
                      className={cn(
                        "inline-flex min-h-[28px] max-w-full items-center gap-1.5 rounded-md px-1.5 py-0.5 -ml-1.5 text-left text-sm font-semibold transition-colors",
                        "hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                        meta.titleClass,
                      )}
                    >
                      <FileText
                        className="h-4 w-4 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <span className="break-words">{item.title || item.filename}</span>
                    </button>
                  ) : (
                    <div
                      className={cn(
                        "flex items-center gap-1.5 text-sm font-semibold",
                        meta.titleClass,
                      )}
                    >
                      <FileText
                        className="h-4 w-4 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <span>{item.title || item.filename}</span>
                    </div>
                  )}

                  <div className="mt-0.5 font-mono text-[11px] text-muted-foreground break-all">
                    {item.filename}
                  </div>
                </div>

                {item.event && (
                  <div className="mt-2 flex items-start gap-1.5 rounded-md bg-muted/50 px-2.5 py-1.5 text-xs text-foreground/85">
                    <GitCommitHorizontal
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary"
                      aria-hidden="true"
                    />
                    <span>{item.event}</span>
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
