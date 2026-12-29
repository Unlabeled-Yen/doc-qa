// RightRail：右欄雙分頁容器，可在「本次引用依據」與「文件全文檢視」之間切換。
import { BookOpen, Quote } from "lucide-react";
import { cn } from "@/lib/utils";
import type { RightTab } from "@/hooks/useDocQa";
import type { DocumentDetail, SourcePassage } from "@/types/api";
import { DocumentViewer } from "./document-viewer";
import { SourceCitationRail } from "./source-citation-rail";

export interface RightRailProps {
  activeTab: RightTab;
  onTabChange: (tab: RightTab) => void;
  sources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  docViewerDoc: DocumentDetail | null;
  docViewerLoading: boolean;
  docViewerError: string | null;
  docViewerTargetPage: number | null;
  docViewerHighlight: string;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
}

export function RightRail({
  activeTab,
  onTabChange,
  sources,
  activeSourceN,
  onSelectSource,
  docViewerDoc,
  docViewerLoading,
  docViewerError,
  docViewerTargetPage,
  docViewerHighlight,
  onOpenDocViewer,
}: RightRailProps) {
  return (
    <div className="flex h-full flex-col overflow-hidden bg-background/40">
      {/* 雙分頁切換列 */}
      <div
        role="tablist"
        aria-label="右欄查證視圖"
        className="flex shrink-0 items-center gap-1 border-b border-border bg-card p-2"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "citations"}
          onClick={() => onTabChange("citations")}
          className={cn(
            "inline-flex min-h-[32px] flex-1 items-center justify-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            activeTab === "citations"
              ? "bg-primary text-primary-foreground shadow-sm"
              : "text-muted-foreground hover:bg-muted hover:text-foreground"
          )}
        >
          <Quote className="h-3.5 w-3.5" aria-hidden="true" />
          <span>本次引用依據</span>
          {sources.length > 0 && (
            <span
              className={cn(
                "tabular-nums rounded-full px-1.5 py-0 text-[11px]",
                activeTab === "citations"
                  ? "bg-primary-foreground/20 text-primary-foreground"
                  : "bg-muted text-muted-foreground"
              )}
            >
              {sources.length}
            </span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "document"}
          onClick={() => onTabChange("document")}
          className={cn(
            "inline-flex min-h-[32px] flex-1 items-center justify-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            activeTab === "document"
              ? "bg-primary text-primary-foreground shadow-sm"
              : "text-muted-foreground hover:bg-muted hover:text-foreground"
          )}
        >
          <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
          <span className="truncate max-w-[110px]">
            {docViewerDoc ? docViewerDoc.title : "文件全文檢視"}
          </span>
        </button>
      </div>

      {/* 分頁內容區 */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === "citations" ? (
          <SourceCitationRail
            sources={sources}
            activeSourceN={activeSourceN}
            onSelectSource={onSelectSource}
            onOpenDocViewer={onOpenDocViewer}
          />
        ) : (
          <DocumentViewer
            doc={docViewerDoc}
            loading={docViewerLoading}
            error={docViewerError}
            targetPage={docViewerTargetPage}
            highlightText={docViewerHighlight}
            onOpenDocViewer={onOpenDocViewer}
          />
        )}
      </div>
    </div>
  );
}
