/**
 * SourcesSummary — 自研實作（對齊規格書 #14 互動概念，未複製外部未授權程式碼）
 * - 在回答下方彙整本次引用的不重複文件數與段落數
 * - 點擊任一來源膠囊觸發 onSelectSource，窄螢幕可同步觸發 onOpenRightDrawer
 */

import * as React from "react";
import { BookOpenCheck, FileText, PanelRightOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import type { SourcePassage, SourcesSummaryProps } from "@/types/api";

interface DocSummary {
  docId: number;
  title: string;
  filename: string;
  passages: SourcePassage[];
}

export function SourcesSummary({
  sources,
  activeSourceN,
  onSelectSource,
  onOpenRightDrawer,
}: SourcesSummaryProps) {
  const docGroups = React.useMemo<DocSummary[]>(() => {
    const map = new Map<number, DocSummary>();
    for (const s of sources) {
      let existing = map.get(s.doc_id);
      if (!existing) {
        existing = {
          docId: s.doc_id,
          title: s.title || s.filename,
          filename: s.filename,
          passages: [],
        };
        map.set(s.doc_id, existing);
      }
      existing.passages.push(s);
    }
    return Array.from(map.values());
  }, [sources]);

  if (sources.length === 0) return null;

  return (
    <section
      aria-label="本次回答引用來源彙整"
      className="rounded-lg border border-border bg-card/80 p-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-foreground">
          <BookOpenCheck className="h-4 w-4 text-primary" aria-hidden="true" />
          <span className="tabular-nums">
            採用 {docGroups.length} 份文件・共 {sources.length} 個檢索段落
          </span>
        </div>

        {onOpenRightDrawer && (
          <button
            type="button"
            onClick={onOpenRightDrawer}
            aria-label="開啟右側來源原文抽屜"
            className="inline-flex min-h-[28px] items-center gap-1.5 rounded-md border border-border bg-background px-2.5 text-xs font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:hidden"
          >
            <PanelRightOpen className="h-3.5 w-3.5" aria-hidden="true" />
            <span>開啟來源原文</span>
          </button>
        )}
      </div>

      <div className="mt-2.5 flex flex-wrap gap-1.5">
        {docGroups.map((doc) => {
          const primary = doc.passages[0];
          const isActive =
            activeSourceN !== null &&
            doc.passages.some((p) => p.n === activeSourceN);
          const count = doc.passages.length;

          return (
            <button
              key={doc.docId}
              type="button"
              onClick={() => {
                onSelectSource(primary.n);
                onOpenRightDrawer?.();
              }}
              aria-label={`查看來源文件 ${doc.title}，共 ${count} 段`}
              className={cn(
                "inline-flex min-h-[28px] max-w-full items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs transition-colors tabular-nums",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                isActive
                  ? "border-primary bg-primary/15 font-semibold text-primary dark:bg-primary/25"
                  : "border-border bg-background text-foreground hover:border-primary/50 hover:bg-secondary/60",
              )}
            >
              <FileText className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
              <span className="font-mono text-[11px] text-primary">
                [{doc.passages.map((p) => p.n).join(",")}]
              </span>
              <span className="max-w-[190px] truncate">{doc.title}</span>
              {count > 1 && (
                <span className="rounded bg-muted px-1 py-0.2 text-[10px] text-muted-foreground">
                  {count}段
                </span>
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}
