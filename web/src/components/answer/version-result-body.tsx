// VersionResultBody：「版本差異」回答。上方為現行結論，下方以分頁切換條文變更對照、版本演進時間軸與查詢過程。
import { useMemo } from "react";
import * as Tabs from "@radix-ui/react-tabs";
import { ChevronDown, GitCompare, History, Layers } from "lucide-react";
import { CalculatorCard } from "@/components/ai/calculator-card";
import { TraceInspector } from "@/components/ai/trace-inspector";
import { VersionTimeline } from "@/components/ui/version-timeline";
import { rankVersionChanges, type RankedChange } from "@/lib/diff-ranking";
import type { SourcePassage } from "@/types/api";
import { ClauseDiff } from "./clause-diff";
import type { OpenDocViewer, ResultBodyProps } from "./result-body-props";
import { SentenceList } from "./sentence-list";

const TAB_TRIGGER_CLASS =
  "inline-flex min-h-[32px] flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium text-muted-foreground transition-colors data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

interface VersionResultBodyProps extends ResultBodyProps {
  onOpenDocByFilename: (filename: string, page?: number | null) => void;
}

function RankedDiffList({
  entries,
  allSources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: {
  entries: RankedChange[];
  allSources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: OpenDocViewer;
}) {
  return (
    <>
      {entries.map(({ key, change, item }) => (
        <ClauseDiff
          key={key}
          oldLabel={change.old_label}
          newLabel={change.new_label}
          oldText={item.old}
          newText={item.new}
          oldSources={change.old_sources}
          newSources={change.new_sources}
          allSources={allSources}
          activeSourceN={activeSourceN}
          onSelectSource={onSelectSource}
          onOpenDocViewer={onOpenDocViewer}
          rule={change.rule}
        />
      ))}
    </>
  );
}

export function VersionResultBody({
  result,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
  onOpenDocByFilename,
}: VersionResultBodyProps) {
  // 依與提問的相關度排序條文變更，低相關條目收進「附帶對照」
  const { substantive, secondary } = useMemo(
    () => rankVersionChanges(result),
    [result]
  );

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-border bg-card p-4 shadow-sm">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          現行結論
        </h3>
        <SentenceList
          sentences={result.sentences}
          allSources={result.sources}
          activeSourceN={activeSourceN}
          onSelectSource={onSelectSource}
          onOpenDocViewer={onOpenDocViewer}
        />
      </div>

      {result.calculations && result.calculations.length > 0 && (
        <CalculatorCard
          calculations={result.calculations}
          allSources={result.sources}
          activeSourceN={activeSourceN}
          onSelectSource={onSelectSource}
          onOpenDocViewer={onOpenDocViewer}
        />
      )}

      {/* 三個分頁：預設只顯示條文變更，時間軸與查詢過程需要時再點開 */}
      <Tabs.Root defaultValue="diff" className="space-y-3">
        <Tabs.List
          aria-label="版本差異檢視分頁"
          className="inline-flex w-full flex-wrap gap-1 rounded-lg border border-border bg-muted/60 p-1"
        >
          <Tabs.Trigger value="diff" className={TAB_TRIGGER_CLASS}>
            <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
            <span>條文變更對照</span>
            <span className="tabular-nums rounded-full bg-muted px-1.5 text-[11px]">
              {substantive.length}
            </span>
          </Tabs.Trigger>
          <Tabs.Trigger value="timeline" className={TAB_TRIGGER_CLASS}>
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            <span>版本演進時間軸</span>
            <span className="tabular-nums rounded-full bg-muted px-1.5 text-[11px]">
              {result.timeline.length}
            </span>
          </Tabs.Trigger>
          <Tabs.Trigger value="trace" className={TAB_TRIGGER_CLASS}>
            <Layers className="h-3.5 w-3.5" aria-hidden="true" />
            <span>查詢與核對過程</span>
          </Tabs.Trigger>
        </Tabs.List>

        <Tabs.Content value="diff" className="space-y-3 focus:outline-none">
          {substantive.length > 0 ? (
            <RankedDiffList
              entries={substantive}
              allSources={result.sources}
              activeSourceN={activeSourceN}
              onSelectSource={onSelectSource}
              onOpenDocViewer={onOpenDocViewer}
            />
          ) : (
            <div className="rounded-lg border border-border bg-card p-3 text-xs text-muted-foreground">
              本次版本比對未檢出字詞差異項目，請查看「版本演進時間軸」了解規範效力關係。
            </div>
          )}

          {secondary.length > 0 && (
            <details className="rounded-lg border border-border bg-muted/30 p-2.5">
              <summary className="flex min-h-[28px] cursor-pointer list-none items-center justify-between text-xs font-medium text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded">
                <span className="inline-flex items-center gap-1.5">
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                  展開同份規範／公告其餘 {secondary.length} 條附帶對照
                </span>
              </summary>
              <div className="mt-2.5 space-y-2.5">
                <RankedDiffList
                  entries={secondary}
                  allSources={result.sources}
                  activeSourceN={activeSourceN}
                  onSelectSource={onSelectSource}
                  onOpenDocViewer={onOpenDocViewer}
                />
              </div>
            </details>
          )}
        </Tabs.Content>

        <Tabs.Content value="timeline" className="focus:outline-none">
          <div className="rounded-lg border border-border bg-card p-4">
            <VersionTimeline
              items={result.timeline}
              onSelectDocument={(filename: string) => onOpenDocByFilename(filename)}
            />
          </div>
        </Tabs.Content>

        <Tabs.Content value="trace" className="focus:outline-none">
          <TraceInspector
            trace={result.trace}
            sources={result.sources}
            timing={result.timing}
            tokens={result.tokens}
            topScore={result.top_score}
            onFocusSource={onSelectSource}
            defaultOpen={true}
          />
        </Tabs.Content>
      </Tabs.Root>
    </div>
  );
}
