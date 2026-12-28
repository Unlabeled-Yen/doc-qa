/**
 * InlineCitationGroup — 自研實作（對齊規格書 #13 互動概念，未複製外部未授權程式碼）
 * - 依 doc_id 自動聚合同一句內的多個來源切片為單顆膠囊（例：`[8] 差旅費用辦法 +2`）
 * - 以 @radix-ui/react-popover 提供懸浮／點擊預覽小卡，支援同檔多段 `◀ 1/3 ▶` 切換
 * - 黃底標亮 `marks` 摘錄（純 React 文字節點，無 dangerouslySetInnerHTML），附「在右欄定位」與「檢視全文」動作
 */

import * as React from "react";
import * as Popover from "@radix-ui/react-popover";
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileText,
  LocateFixed,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { InlineCitationGroupProps, SourcePassage } from "@/types/api";

interface CitationDocGroup {
  key: string;
  docId: number;
  title: string;
  passages: SourcePassage[];
  missingNumbers: number[];
}

function truncateTitle(title: string, maxLen = 14): string {
  const clean = title.replace(/\.(pdf|md|txt)$/i, "").trim();
  if (clean.length <= maxLen) return clean;
  return `${clean.slice(0, maxLen - 1)}…`;
}

function buildExcerptWindow(text: string, marks: string[], maxChars = 240): string {
  const normalized = text.replace(/\s+/g, " ").trim();
  if (normalized.length <= maxChars) return normalized;

  const firstMark = marks.find((m) => m && normalized.includes(m));
  if (!firstMark) {
    return `${normalized.slice(0, maxChars - 1)}…`;
  }
  const idx = normalized.indexOf(firstMark);
  const start = Math.max(0, idx - 60);
  const end = Math.min(normalized.length, start + maxChars);
  const prefix = start > 0 ? "…" : "";
  const suffix = end < normalized.length ? "…" : "";
  return `${prefix}${normalized.slice(start, end)}${suffix}`;
}

function renderHighlightedText(text: string, marks: string[]): React.ReactNode {
  const validMarks = Array.from(new Set(marks.map((m) => m.trim()).filter(Boolean))).sort(
    (a, b) => b.length - a.length
  );
  if (validMarks.length === 0) return text;

  type Segment = { text: string; highlighted: boolean };
  let segments: Segment[] = [{ text, highlighted: false }];

  for (const mark of validMarks) {
    segments = segments.flatMap((seg) => {
      if (seg.highlighted || !seg.text.includes(mark)) return [seg];
      const out: Segment[] = [];
      let cursor = 0;
      while (cursor < seg.text.length) {
        const at = seg.text.indexOf(mark, cursor);
        if (at < 0) {
          out.push({ text: seg.text.slice(cursor), highlighted: false });
          break;
        }
        if (at > cursor) {
          out.push({ text: seg.text.slice(cursor, at), highlighted: false });
        }
        out.push({ text: mark, highlighted: true });
        cursor = at + mark.length;
      }
      return out;
    });
  }

  return segments.map((seg, idx) =>
    seg.highlighted ? (
      <mark
        key={idx}
        className="rounded-sm bg-amber-200/80 px-0.5 text-foreground dark:bg-amber-400/30 dark:text-amber-100"
      >
        {seg.text}
      </mark>
    ) : (
      <React.Fragment key={idx}>{seg.text}</React.Fragment>
    )
  );
}

interface CitationGroupPillProps {
  group: CitationDocGroup;
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer?: (docId: number, page?: number | null, highlight?: string) => void;
}

function CitationGroupPill({
  group,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: CitationGroupPillProps) {
  const [open, setOpen] = React.useState(false);
  const [pinned, setPinned] = React.useState(false);
  const [slideIdx, setSlideIdx] = React.useState(0);
  const hoverTimerRef = React.useRef<number | null>(null);

  const passages = group.passages;
  const safeIdx = Math.min(slideIdx, Math.max(0, passages.length - 1));
  const current = passages[safeIdx];
  const isActive =
    activeSourceN !== null && passages.some((p) => p.n === activeSourceN);

  React.useEffect(() => {
    if (activeSourceN !== null) {
      const matchIndex = passages.findIndex((p) => p.n === activeSourceN);
      if (matchIndex >= 0) {
        setSlideIdx(matchIndex);
      }
    }
  }, [activeSourceN, passages]);

  React.useEffect(() => {
    return () => {
      if (hoverTimerRef.current !== null) {
        window.clearTimeout(hoverTimerRef.current);
      }
    };
  }, []);

  const clearHoverTimer = () => {
    if (hoverTimerRef.current !== null) {
      window.clearTimeout(hoverTimerRef.current);
      hoverTimerRef.current = null;
    }
  };

  const handleMouseEnter = () => {
    clearHoverTimer();
    if (!pinned) {
      hoverTimerRef.current = window.setTimeout(() => setOpen(true), 160);
    }
  };

  const handleMouseLeave = () => {
    clearHoverTimer();
    if (!pinned) {
      hoverTimerRef.current = window.setTimeout(() => setOpen(false), 180);
    }
  };

  if (!current) {
    return (
      <span className="inline-flex min-h-[28px] items-center rounded-full border border-border bg-muted px-2 text-xs font-medium text-muted-foreground tabular-nums">
        [{group.missingNumbers.join(", ")}]
      </span>
    );
  }

  const extraCount = passages.length - 1;
  const labelText = `[${current.n}] ${truncateTitle(group.title)}${
    extraCount > 0 ? ` +${extraCount}` : ""
  }`;
  const excerpt = buildExcerptWindow(current.text, current.marks);

  return (
    <Popover.Root
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) setPinned(false);
      }}
    >
      <Popover.Trigger asChild>
        <button
          type="button"
          onMouseEnter={handleMouseEnter}
          onMouseLeave={handleMouseLeave}
          onClick={() => {
            clearHoverTimer();
            const nextOpen = !(open && pinned);
            setPinned(nextOpen);
            setOpen(nextOpen);
            onSelectSource(current.n);
          }}
          aria-label={`引用來源 ${group.title}，共 ${passages.length} 個段落，目前顯示第 ${current.n} 號`}
          className={cn(
            "inline-flex min-h-[28px] max-w-full items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors tabular-nums",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
            isActive || open
              ? "border-primary bg-primary/15 text-primary dark:bg-primary/25"
              : "border-border bg-secondary/70 text-secondary-foreground hover:border-primary/50 hover:bg-secondary",
          )}
        >
          <FileText className="h-3 w-3 shrink-0 opacity-75" aria-hidden="true" />
          <span className="truncate">{labelText}</span>
        </button>
      </Popover.Trigger>

      <Popover.Portal>
        <Popover.Content
          side="top"
          align="start"
          sideOffset={6}
          collisionPadding={12}
          onMouseEnter={handleMouseEnter}
          onMouseLeave={handleMouseLeave}
          className="z-50 w-[min(92vw,380px)] rounded-lg border border-border bg-popover p-3 text-popover-foreground shadow-lg focus-visible:outline-none"
        >
          <div className="flex items-start justify-between gap-2 border-b border-border pb-2">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <span className="inline-flex h-5 items-center rounded bg-primary/15 px-1.5 font-mono text-[11px] text-primary tabular-nums">
                  [{current.n}]
                </span>
                <span className="truncate">{current.title || current.filename}</span>
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-muted-foreground tabular-nums">
                {current.date && <span>日期：{current.date}</span>}
                {current.page !== null && (
                  <span>
                    頁碼：P.{current.page}
                    {current.page_end && current.page_end !== current.page
                      ? `–${current.page_end}`
                      : ""}
                  </span>
                )}
                {current.heading && (
                  <span className="truncate max-w-[200px]">{current.heading}</span>
                )}
              </div>
            </div>

            <button
              type="button"
              onClick={() => {
                setPinned(false);
                setOpen(false);
              }}
              aria-label="關閉引用預覽"
              className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>

          <div className="mt-2.5 max-h-44 overflow-y-auto rounded-md bg-muted/50 p-2.5 text-xs leading-relaxed text-foreground">
            {renderHighlightedText(excerpt, current.marks)}
          </div>

          {current.note && (
            <p className="mt-2 text-[11px] text-amber-700 dark:text-amber-300">
              {current.note}
            </p>
          )}

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 pt-1">
            {passages.length > 1 ? (
              <div className="inline-flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => {
                    const nextIdx = (safeIdx - 1 + passages.length) % passages.length;
                    setSlideIdx(nextIdx);
                    onSelectSource(passages[nextIdx].n);
                  }}
                  aria-label="上一個同文件引用段落"
                  className="inline-flex h-7 w-7 items-center justify-center rounded border border-border bg-background text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <span className="px-1.5 text-xs font-medium text-muted-foreground tabular-nums">
                  {safeIdx + 1} / {passages.length}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    const nextIdx = (safeIdx + 1) % passages.length;
                    setSlideIdx(nextIdx);
                    onSelectSource(passages[nextIdx].n);
                  }}
                  aria-label="下一個同文件引用段落"
                  className="inline-flex h-7 w-7 items-center justify-center rounded border border-border bg-background text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            ) : (
              <span className="text-[11px] text-muted-foreground">{current.filename}</span>
            )}

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => {
                  onSelectSource(current.n);
                  setPinned(false);
                  setOpen(false);
                }}
                aria-label={`在右欄定位第 ${current.n} 號來源`}
                className="inline-flex min-h-[28px] items-center gap-1 rounded-md border border-border bg-background px-2.5 text-xs font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <LocateFixed className="h-3.5 w-3.5" aria-hidden="true" />
                <span>在右欄定位</span>
              </button>

              {onOpenDocViewer && (
                <button
                  type="button"
                  onClick={() => {
                    onOpenDocViewer(
                      current.doc_id,
                      current.page,
                      current.marks[0] ?? current.heading ?? current.text.slice(0, 40),
                    );
                    setPinned(false);
                    setOpen(false);
                  }}
                  aria-label={`檢視 ${current.title || current.filename} 全文`}
                  className="inline-flex min-h-[28px] items-center gap-1 rounded-md bg-primary px-2.5 text-xs font-medium text-primary-foreground hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>檢視全文</span>
                </button>
              )}
            </div>
          </div>

          <Popover.Arrow className="fill-border" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

export function InlineCitationGroup({
  sourceNumbers,
  allSources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: InlineCitationGroupProps) {
  const groups = React.useMemo<CitationDocGroup[]>(() => {
    const byN = new Map<number, SourcePassage>();
    for (const s of allSources) {
      byN.set(s.n, s);
    }

    const orderedKeys: string[] = [];
    const map = new Map<string, CitationDocGroup>();

    for (const n of sourceNumbers) {
      const passage = byN.get(n);
      if (!passage) {
        const key = `missing-${n}`;
        if (!map.has(key)) {
          orderedKeys.push(key);
          map.set(key, {
            key,
            docId: -n,
            title: `來源 ${n}`,
            passages: [],
            missingNumbers: [n],
          });
        }
        continue;
      }

      const key = `doc-${passage.doc_id}`;
      let group = map.get(key);
      if (!group) {
        group = {
          key,
          docId: passage.doc_id,
          title: passage.title || passage.filename,
          passages: [],
          missingNumbers: [],
        };
        orderedKeys.push(key);
        map.set(key, group);
      }
      if (!group.passages.some((p) => p.n === passage.n)) {
        group.passages.push(passage);
      }
    }

    return orderedKeys.map((k) => map.get(k)!);
  }, [sourceNumbers, allSources]);

  if (groups.length === 0) return null;

  return (
    <span className="inline-flex flex-wrap items-center gap-1.5 align-middle">
      {groups.map((group) => (
        <CitationGroupPill
          key={group.key}
          group={group}
          activeSourceN={activeSourceN}
          onSelectSource={onSelectSource}
          onOpenDocViewer={onOpenDocViewer}
        />
      ))}
    </span>
  );
}
