// GroundedResultBody：「有依據」回答，呈現逐句結論、程式試算結果與可折疊的查詢過程。
import { CalculatorCard } from "@/components/ai/calculator-card";
import { TraceInspector } from "@/components/ai/trace-inspector";
import type { ResultBodyProps } from "./result-body-props";
import { SentenceList } from "./sentence-list";

export function GroundedResultBody({
  result,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: ResultBodyProps) {
  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-border bg-card p-4 shadow-sm">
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
