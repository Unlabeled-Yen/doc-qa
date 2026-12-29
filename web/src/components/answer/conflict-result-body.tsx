// ConflictResultBody：「內容矛盾」回答。並排列出互相矛盾的段落，不替使用者選邊，
// 並提供按鈕在左欄篩出相關文件以補填日期或統一標題。
import { Scale } from "lucide-react";
import { cn } from "@/lib/utils";
import { InlineCitationGroup } from "@/components/ai/inline-citation";
import { TraceInspector } from "@/components/ai/trace-inspector";
import type { ResultBodyProps } from "./result-body-props";

interface ConflictResultBodyProps extends ResultBodyProps {
  onFocusConflictDocs: (docIds: number[]) => void;
}

export function ConflictResultBody({
  result,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
  onFocusConflictDocs,
}: ConflictResultBodyProps) {
  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-orange-300/80 bg-orange-50/60 p-4 dark:border-orange-900/50 dark:bg-orange-950/20">
        <div className="flex items-start gap-2">
          <Scale
            className="mt-0.5 h-4 w-4 shrink-0 text-orange-700 dark:text-orange-300"
            aria-hidden="true"
          />
          <div className="space-y-1">
            <p className="text-[16px] font-semibold text-foreground">
              目前無法確定，文件之間寫法不同。
            </p>
            <p className="text-xs text-muted-foreground">
              系統不替使用者私自選邊，請向權責單位確認；若您已知悉何者為新版本，可在左欄補上生效日期或統一文件標題。
            </p>
          </div>
        </div>
      </div>

      {result.conflicts.map((pair) => {
        const pairDocIds = pair
          .map((side) => result.sources.find((s) => s.n === side.source)?.doc_id)
          .filter((id): id is number => typeof id === "number");

        return (
          // 每組矛盾由兩個來源編號唯一決定
          <div key={pair.map((side) => side.source).join("-")} className="space-y-2.5">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {pair.map((side, sIdx) => {
                const isHighlighted = activeSourceN === side.source;
                return (
                  <div
                    key={`${side.source}-${sIdx}`}
                    className={cn(
                      "rounded-lg border bg-card p-3.5 transition-colors",
                      isHighlighted
                        ? "border-primary ring-1 ring-primary/40 bg-primary/5"
                        : "border-border"
                    )}
                  >
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-1.5 text-xs font-semibold text-muted-foreground">
                      <span>{side.context}</span>
                      <InlineCitationGroup
                        sourceNumbers={[side.source]}
                        allSources={result.sources}
                        activeSourceN={activeSourceN}
                        onSelectSource={onSelectSource}
                        onOpenDocViewer={onOpenDocViewer}
                      />
                    </div>
                    <p className="text-[14px] leading-[1.68] text-foreground whitespace-pre-wrap tabular-nums">
                      {side.text}
                    </p>
                  </div>
                );
              })}
            </div>

            {pairDocIds.length > 0 && (
              <button
                type="button"
                onClick={() => onFocusConflictDocs(pairDocIds)}
                className="inline-flex min-h-[32px] items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1 text-xs font-medium text-primary hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                在左欄篩出這兩份文件以檢查／補填日期
              </button>
            )}
          </div>
        );
      })}

      <TraceInspector
        trace={result.trace}
        sources={result.sources}
        timing={result.timing}
        tokens={result.tokens}
        topScore={result.top_score}
        onFocusSource={onSelectSource}
        defaultOpen={false}
      />
    </div>
  );
}
