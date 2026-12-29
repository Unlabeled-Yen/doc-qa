// InsufficientResultBody：「資料不足」回答，說明缺少哪些資訊，並列出最接近的段落與已查詢過的文件。
import { SearchX } from "lucide-react";
import { InlineCitationGroup } from "@/components/ai/inline-citation";
import { TraceInspector } from "@/components/ai/trace-inspector";
import type { ResultBodyProps } from "./result-body-props";

/** 列出幾個最接近的段落 */
const NEAREST_PASSAGE_COUNT = 3;
/** 已查詢文件清單預設顯示幾份，超過時可展開 */
const SEARCHED_PREVIEW_COUNT = 12;

export function InsufficientResultBody({
  result,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: ResultBodyProps) {
  const nearest = result.sources.slice(0, NEAREST_PASSAGE_COUNT);
  const searched = result.searched;

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-border bg-card p-4 space-y-2.5">
        <div className="flex items-start gap-2">
          <SearchX
            className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground"
            aria-hidden="true"
          />
          <div className="space-y-1">
            <p className="text-[16px] font-semibold text-foreground">
              現有文件不足以回答這個問題。
            </p>
            {result.missing && (
              <p className="text-sm text-foreground">
                <span className="font-medium text-muted-foreground">缺少資訊：</span>
                {result.missing}
              </p>
            )}
          </div>
        </div>

        {nearest.length > 0 && (
          <div className="border-t border-border pt-2.5 space-y-1.5">
            <div className="text-xs font-medium text-muted-foreground">
              最接近的 {nearest.length} 個段落：
            </div>
            <div className="space-y-1.5">
              {nearest.map((s) => (
                <div
                  key={s.n}
                  className="flex flex-wrap items-center justify-between gap-2 rounded bg-muted/40 px-2.5 py-1.5 text-xs"
                >
                  <span className="text-foreground">
                    {s.title}
                    {s.heading ? `／${s.heading}` : ""}
                  </span>
                  <InlineCitationGroup
                    sourceNumbers={[s.n]}
                    allSources={result.sources}
                    activeSourceN={activeSourceN}
                    onSelectSource={onSelectSource}
                    onOpenDocViewer={onOpenDocViewer}
                  />
                </div>
              ))}
            </div>
          </div>
        )}

        {searched.length > 0 && (
          <div className="border-t border-border pt-2.5 text-xs text-muted-foreground">
            <p>
              已查詢{" "}
              <span className="tabular-nums font-medium text-foreground">
                {searched.length}
              </span>{" "}
              份文件：
              {searched.slice(0, SEARCHED_PREVIEW_COUNT).join("、")}
              {searched.length > SEARCHED_PREVIEW_COUNT ? "…" : ""}
            </p>
            {searched.length > SEARCHED_PREVIEW_COUNT && (
              <details className="mt-1">
                <summary className="cursor-pointer text-primary hover:underline">
                  展開完整已查詢文件清單（{searched.length} 份）
                </summary>
                <p className="mt-1 leading-relaxed text-foreground">
                  {searched.join("、")}
                </p>
              </details>
            )}
          </div>
        )}
      </div>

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
