// SourceCitationRail：右欄「本次引用依據」清單，依角色標示各來源段落，並與回答中的引用編號雙向同步。

import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  ChevronDown,
  ChevronRight,
  FileSearch,
  Quote,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { SourcePassage, SourceRole } from "@/types/api";

export interface SourceCitationRailProps {
  sources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
}

const ROLE_STYLES: Record<SourceRole, string> = {
  retrieved:
    "bg-secondary text-secondary-foreground border-border",
  amendment:
    "bg-sky-100 text-sky-900 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-800/60",
  old_version:
    "bg-slate-200 text-slate-800 border-slate-300 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700",
  conflict:
    "bg-orange-100 text-orange-900 border-orange-200 dark:bg-orange-950/60 dark:text-orange-200 dark:border-orange-800/60",
  second_hop:
    "bg-emerald-100 text-emerald-900 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-800/60",
  wiki:
    "bg-violet-100 text-violet-900 border-violet-200 dark:bg-violet-950/60 dark:text-violet-200 dark:border-violet-800/60",
};

function getRoleLabel(role: SourceRole, n: number): string {
  switch (role) {
    case "retrieved":
      return `檢索第 ${n} 名`;
    case "amendment":
      return "因公告修改關係加入";
    case "old_version":
      return "舊版對照";
    case "conflict":
      return "矛盾對照";
    case "second_hop":
      return "二輪料號檢索";
    case "wiki":
      return "雙層 Hybrid・Wiki／ERP 彙整";
  }
}

export function HighlightedText({
  text,
  marks,
}: {
  text: string;
  marks: string[];
}) {
  const validMarks = marks.filter((m) => m.length > 0);
  if (validMarks.length === 0) {
    return (
      <pre className="mt-2 whitespace-pre-wrap break-words font-sans text-[14px] leading-[1.68] text-foreground">
        {text}
      </pre>
    );
  }

  type Part = { text: string; hit: boolean };
  let parts: Part[] = [{ text, hit: false }];

  for (const mark of validMarks) {
    const nextParts: Part[] = [];
    for (const part of parts) {
      if (part.hit) {
        nextParts.push(part);
        continue;
      }
      let remaining = part.text;
      let idx = remaining.indexOf(mark);
      if (idx < 0) {
        nextParts.push(part);
        continue;
      }
      while (idx >= 0) {
        if (idx > 0) {
          nextParts.push({ text: remaining.slice(0, idx), hit: false });
        }
        nextParts.push({ text: mark, hit: true });
        remaining = remaining.slice(idx + mark.length);
        idx = remaining.indexOf(mark);
      }
      if (remaining) {
        nextParts.push({ text: remaining, hit: false });
      }
    }
    parts = nextParts;
  }

  let offset = 0;
  return (
    <pre className="mt-2 whitespace-pre-wrap break-words font-sans text-[14px] leading-[1.68] text-foreground">
      {parts.map((p) => {
        const partKey = `${offset}-${p.hit ? "h" : "t"}`;
        offset += p.text.length;
        return p.hit ? (
          <mark
            key={partKey}
            className="rounded bg-[#fff0a8] px-0.5 text-foreground dark:bg-amber-400/35 dark:text-amber-50"
          >
            {p.text}
          </mark>
        ) : (
          <span key={partKey}>{p.text}</span>
        );
      })}
    </pre>
  );
}

interface SourceCardProps {
  source: SourcePassage;
  isActive: boolean;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
}

function SourceCard({
  source,
  isActive,
  onSelectSource,
  onOpenDocViewer,
}: SourceCardProps) {
  const pageText = source.page
    ? `第 ${source.page}${
        source.page_end && source.page_end > source.page
          ? `–${source.page_end}`
          : ""
      } 頁`
    : "無頁碼";

  const isPdf = source.filename.toLowerCase().endsWith(".pdf");

  return (
    <article
      id={`source-card-${source.n}`}
      tabIndex={0}
      role="button"
      aria-pressed={isActive}
      onClick={() => onSelectSource(source.n)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelectSource(source.n);
        }
      }}
      className={cn(
        "cursor-pointer rounded-lg border p-3 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        isActive
          ? "border-primary bg-primary/5 ring-2 ring-primary/40 shadow-sm"
          : "border-border bg-card hover:border-primary/40"
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-1.5">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span className="tabular-nums inline-flex h-5 min-w-[24px] items-center justify-center rounded bg-primary px-1.5 text-[11px] font-bold text-primary-foreground">
              [{source.n}]
            </span>
            <h4 className="truncate text-xs font-semibold text-foreground">
              {source.title || source.filename}
            </h4>
          </div>
          <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
            {source.filename}
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center justify-end gap-1">
          {typeof source.rank?.rerank_rank === "number" && (
            <span className="tabular-nums shrink-0 rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-800 dark:border-indigo-800/60 dark:bg-indigo-950/60 dark:text-indigo-200">
              精排 #{source.rank.rerank_rank}
              {typeof source.rank.rerank_score === "number"
                ? ` · ${source.rank.rerank_score.toFixed(2)}`
                : ""}
            </span>
          )}
          <span
            className={cn(
              "shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-medium",
              ROLE_STYLES[source.role]
            )}
          >
            {getRoleLabel(source.role, source.n)}
          </span>
        </div>
      </div>

      <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted-foreground tabular-nums">
        <span>{pageText}</span>
        {source.heading && <span>・{source.heading}</span>}
        {source.date && <span>・{source.date}</span>}
      </div>

      {source.note && (
        <div className="mt-1.5 inline-block rounded bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-900 dark:bg-amber-950/60 dark:text-amber-200">
          {source.note}
        </div>
      )}

      <HighlightedText text={source.text} marks={source.marks} />

      <div className="mt-2.5 flex items-center justify-end border-t border-border/60 pt-2">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onOpenDocViewer(
              source.doc_id,
              source.page,
              source.marks[0] || source.text.slice(0, 40)
            );
          }}
          className="inline-flex min-h-[28px] items-center gap-1 rounded border border-border bg-background px-2.5 py-1 text-[11px] font-medium text-primary hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <BookOpen className="h-3 w-3" aria-hidden="true" />
          {isPdf ? "閱讀整份文件／PDF 原頁" : "閱讀整份文件"}
        </button>
      </div>
    </article>
  );
}

export function SourceCitationRail({
  sources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: SourceCitationRailProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [othersOpen, setOthersOpen] = useState(false);

  const used = sources.filter((s) => s.marks.length > 0);
  const unused = sources.filter((s) => s.marks.length === 0);

  const coreSources = used.length > 0 ? used : unused.slice(0, 3);
  const otherSources = used.length > 0 ? unused : unused.slice(3);

  // 若選取的來源位於收合區則自動展開，並平滑捲動至對應來源卡
  useEffect(() => {
    if (activeSourceN === null) return;
    if (otherSources.some((s) => s.n === activeSourceN)) {
      setOthersOpen(true);
    }
    const timer = window.setTimeout(() => {
      const target = document.getElementById(`source-card-${activeSourceN}`);
      target?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 60);
    return () => window.clearTimeout(timer);
  }, [activeSourceN, otherSources]);

  if (sources.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center text-xs text-muted-foreground">
        <FileSearch
          className="mb-2.5 h-8 w-8 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="font-medium text-foreground">尚未顯示引用來源</p>
        <p className="mt-1 max-w-[240px] leading-relaxed">
          提問回答後，這裡會顯示引用的規章原文段落並以黃底標亮出處；點選左欄任一文件也可直接閱讀全文。
        </p>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="space-y-3 p-3">
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
          <Quote className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          核心引用依據（{coreSources.length}）
        </span>
        <span className="text-[11px]">點擊卡片可同步高亮回答句</span>
      </div>

      <div className="space-y-2.5">
        {coreSources.map((s) => (
          <SourceCard
            key={s.n}
            source={s}
            isActive={activeSourceN === s.n}
            onSelectSource={onSelectSource}
            onOpenDocViewer={onOpenDocViewer}
          />
        ))}
      </div>

      {otherSources.length > 0 && (
        <div className="rounded-lg border border-border bg-muted/30">
          <button
            type="button"
            aria-expanded={othersOpen}
            onClick={() => setOthersOpen((v) => !v)}
            className="flex min-h-[34px] w-full items-center justify-between px-3 py-1.5 text-xs font-medium text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-lg"
          >
            <span className="inline-flex items-center gap-1.5">
              {othersOpen ? (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              其他找回的候選段落（{otherSources.length}）
            </span>
          </button>
          {othersOpen && (
            <div className="space-y-2.5 border-t border-border p-2.5">
              {otherSources.map((s) => (
                <SourceCard
                  key={s.n}
                  source={s}
                  isActive={activeSourceN === s.n}
                  onSelectSource={onSelectSource}
                  onOpenDocViewer={onOpenDocViewer}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
