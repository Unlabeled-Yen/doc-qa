import { useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  ExternalLink,
  FileCode2,
  FileText,
  Link2,
  Loader2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { DocRelationKind, DocumentDetail } from "@/types/api";

export interface DocumentViewerProps {
  doc: DocumentDetail | null;
  loading: boolean;
  error: string | null;
  targetPage: number | null;
  highlightText: string;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
}

type ViewerMode = "chunks" | "pdf";

const RELATION_LABELS: Record<DocRelationKind, string> = {
  superseded_by: "已被取代",
  supersedes: "取代舊版",
  revoked_by: "已被撤回",
  revokes: "撤回",
  amends: "修改",
  corrects: "更正",
  amended_by: "被修改",
};

function HighlightSnippet({
  text,
  highlight,
}: {
  text: string;
  highlight: string;
}) {
  const needle = highlight.trim();
  if (!needle) {
    return (
      <pre className="whitespace-pre-wrap break-words font-sans text-[14px] leading-[1.7] text-foreground">
        {text}
      </pre>
    );
  }
  const idx = text.indexOf(needle);
  if (idx < 0) {
    return (
      <pre className="whitespace-pre-wrap break-words font-sans text-[14px] leading-[1.7] text-foreground">
        {text}
      </pre>
    );
  }
  return (
    <pre className="whitespace-pre-wrap break-words font-sans text-[14px] leading-[1.7] text-foreground">
      <span>{text.slice(0, idx)}</span>
      <mark className="rounded bg-[#fff0a8] px-0.5 text-foreground dark:bg-amber-400/35 dark:text-amber-50">
        {needle}
      </mark>
      <span>{text.slice(idx + needle.length)}</span>
    </pre>
  );
}

export function DocumentViewer({
  doc,
  loading,
  error,
  targetPage,
  highlightText,
  onOpenDocViewer,
}: DocumentViewerProps) {
  const [mode, setMode] = useState<ViewerMode>("chunks");
  const [pdfPage, setPdfPage] = useState<number>(targetPage ?? 1);

  const isPdf = Boolean(
    doc && doc.filename.toLowerCase().endsWith(".pdf") && doc.has_raw_file
  );

  // Reset mode & target page when switching documents or targetPage changes
  useEffect(() => {
    setMode("chunks");
    setPdfPage(targetPage && targetPage > 0 ? targetPage : 1);
  }, [doc?.id, targetPage]);

  // Scroll to target chunk when in chunks mode
  useEffect(() => {
    if (!doc || mode !== "chunks") return;
    const needle = highlightText.trim();
    const targetChunk = doc.chunks.find((c) => {
      if (needle && c.text.includes(needle)) return true;
      if (targetPage && c.page !== null) {
        const end = c.page_end ?? c.page;
        return targetPage >= c.page && targetPage <= end;
      }
      return false;
    });
    if (targetChunk) {
      const timer = window.setTimeout(() => {
        document
          .getElementById(`doc-chunk-${targetChunk.id}`)
          ?.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 60);
      return () => window.clearTimeout(timer);
    }
  }, [doc, mode, targetPage, highlightText]);

  if (loading) {
    return (
      <div
        className="flex h-full flex-col items-center justify-center gap-2 p-6 text-xs text-muted-foreground"
        aria-busy="true"
      >
        <Loader2 className="h-5 w-5 animate-spin text-primary" aria-hidden="true" />
        <span>正在載入文件全文與章節切片…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4">
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center text-xs text-muted-foreground">
        <BookOpen
          className="mb-2.5 h-8 w-8 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="font-medium text-foreground">純閱讀全文檢視（Analog Default）</p>
        <p className="mt-1 max-w-[260px] leading-relaxed">
          點選左欄任一文件卡片，或點擊引用來源卡上的「閱讀整份文件」，即可不經模型直接查閱完整條文或 PDF 原頁。
        </p>
      </div>
    );
  }

  const rawFileUrl = `/api/documents/${doc.id}/file`;

  return (
    <div className="flex h-full flex-col overflow-hidden">
      {/* Document Metadata Header */}
      <div className="shrink-0 space-y-2 border-b border-border bg-card p-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-foreground leading-snug">
              {doc.title}
            </h3>
            <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
              {doc.filename}
            </p>
          </div>
          {doc.has_raw_file && (
            <a
              href={`${rawFileUrl}${isPdf ? `#page=${pdfPage}` : ""}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-[28px] shrink-0 items-center gap-1 rounded border border-border bg-background px-2 py-0.5 text-[11px] font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
              原檔
            </a>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-[11px] tabular-nums text-muted-foreground">
          {doc.doc_no && (
            <span className="rounded bg-muted px-1.5 py-0.5 text-foreground">
              {doc.doc_no}
            </span>
          )}
          {doc.version && (
            <span className="rounded bg-muted px-1.5 py-0.5 text-foreground">
              版本 {doc.version}
            </span>
          )}
          {doc.effective_date && (
            <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
              生效 {doc.effective_date}
            </span>
          )}
          {doc.announce_date && (
            <span className="rounded bg-sky-100 px-1.5 py-0.5 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200">
              公告 {doc.announce_date}
            </span>
          )}
          <span>共 {doc.chunks.length} 個切片</span>
        </div>

        {/* Version Relations Chain */}
        {doc.relations && doc.relations.length > 0 && (
          <div className="flex flex-wrap items-center gap-1 pt-0.5">
            {doc.relations.map((rel, idx) => (
              <button
                key={`${rel.kind}-${rel.doc_id}-${idx}`}
                type="button"
                onClick={() => onOpenDocViewer(rel.doc_id)}
                className="inline-flex min-h-[28px] items-center gap-1 rounded border border-border bg-secondary/60 px-2 py-0.5 text-[11px] text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Link2 className="h-3 w-3 text-primary" aria-hidden="true" />
                <span className="font-medium">
                  {RELATION_LABELS[rel.kind] ?? rel.kind}：
                </span>
                <span className="max-w-[160px] truncate">{rel.title}</span>
              </button>
            ))}
          </div>
        )}

        {/* Dual-mode switch: Structured Chunks vs PDF Original Page */}
        {isPdf && (
          <div
            className="flex items-center gap-1 rounded-md border border-border bg-muted/60 p-0.5 text-xs"
            role="tablist"
            aria-label="全文檢視模式"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === "chunks"}
              onClick={() => setMode("chunks")}
              className={cn(
                "inline-flex min-h-[28px] flex-1 items-center justify-center gap-1 rounded px-2 py-1 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                mode === "chunks"
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              <FileCode2 className="h-3.5 w-3.5" aria-hidden="true" />
              結構化切片全文
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "pdf"}
              onClick={() => setMode("pdf")}
              className={cn(
                "inline-flex min-h-[28px] flex-1 items-center justify-center gap-1 rounded px-2 py-1 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                mode === "pdf"
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              <FileText className="h-3.5 w-3.5" aria-hidden="true" />
              PDF 原頁預覽（第 {pdfPage} 頁）
            </button>
          </div>
        )}
      </div>

      {/* Mode Body */}
      {mode === "pdf" && isPdf ? (
        <div className="flex flex-1 flex-col overflow-hidden bg-muted/20">
          <div className="flex items-center justify-between border-b border-border bg-card/80 px-3 py-1.5 text-xs">
            <span className="text-muted-foreground tabular-nums">
              跳至頁碼：
            </span>
            <div className="flex items-center gap-1.5">
              <input
                type="number"
                min={1}
                value={pdfPage}
                onChange={(e) =>
                  setPdfPage(Math.max(1, Number(e.target.value) || 1))
                }
                aria-label="PDF 頁碼"
                className="w-16 rounded border border-input bg-card px-2 py-0.5 text-xs tabular-nums text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              <a
                href={`${rawFileUrl}#page=${pdfPage}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[28px] items-center gap-1 rounded px-2 text-primary hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                新分頁開啟
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            </div>
          </div>
          <iframe
            key={`${doc.id}-${pdfPage}`}
            src={`${rawFileUrl}#page=${pdfPage}`}
            title={`${doc.title} PDF 原頁預覽`}
            className="h-full w-full flex-1 border-0"
          />
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
          {doc.chunks.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              此文件目前沒有可檢視的文字切片。
            </p>
          ) : (
            doc.chunks.map((chunk) => {
              const needle = highlightText.trim();
              const matchesHighlight = Boolean(
                needle && chunk.text.includes(needle)
              );
              const matchesPage = Boolean(
                targetPage &&
                  chunk.page !== null &&
                  targetPage >= chunk.page &&
                  targetPage <= (chunk.page_end ?? chunk.page)
              );
              const isFocused = matchesHighlight || matchesPage;

              return (
                <section
                  key={chunk.id}
                  id={`doc-chunk-${chunk.id}`}
                  className={cn(
                    "rounded-lg border p-3 transition-colors",
                    isFocused
                      ? "border-primary bg-primary/5 ring-1 ring-primary/30"
                      : "border-border bg-card"
                  )}
                >
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-1.5 border-b border-border/50 pb-1.5 text-[11px] text-muted-foreground tabular-nums">
                    <div className="flex flex-wrap items-center gap-1.5 font-medium text-foreground">
                      <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                        #{chunk.seq + 1}
                      </span>
                      {chunk.heading && <span>{chunk.heading}</span>}
                      {chunk.clause !== null && (
                        <span className="text-primary">
                          第 {chunk.clause} 條
                        </span>
                      )}
                    </div>

                    {chunk.page !== null && (
                      <button
                        type="button"
                        disabled={!isPdf}
                        onClick={() => {
                          if (!isPdf || chunk.page === null) return;
                          setPdfPage(chunk.page);
                          setMode("pdf");
                        }}
                        title={isPdf ? "切換至 PDF 原頁檢視此頁" : undefined}
                        className={cn(
                          "rounded px-1.5 py-0.5 text-[11px]",
                          isPdf
                            ? "bg-secondary text-primary hover:bg-accent cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                            : "bg-muted text-muted-foreground cursor-default"
                        )}
                      >
                        第 {chunk.page}
                        {chunk.page_end && chunk.page_end > chunk.page
                          ? `–${chunk.page_end}`
                          : ""}{" "}
                        頁
                      </button>
                    )}
                  </div>

                  <HighlightSnippet text={chunk.text} highlight={highlightText} />
                </section>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
