// CalculatorCard：呈現後端 Python 確定性試算結果，清楚標示算式、每個運算元的來源（提問或原文段落）與引用依據。
import { Calculator, CheckCircle2, Quote } from "lucide-react";
import { cn } from "@/lib/utils";
import { InlineCitationGroup } from "@/components/ai/inline-citation";
import type { CalculatorCardProps } from "@/types/api";

export function CalculatorCard({
  calculations,
  allSources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: CalculatorCardProps) {
  if (!calculations || calculations.length === 0) return null;

  return (
    <section
      aria-label="程式試算結果"
      className="rounded-lg border border-sky-300/80 bg-sky-50/50 p-4 shadow-sm dark:border-sky-800/70 dark:bg-sky-950/25 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-sky-200/80 pb-2.5 dark:border-sky-800/60">
        <div className="flex items-center gap-2 text-xs font-semibold text-sky-950 dark:text-sky-100">
          <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-sky-600/15 text-sky-700 dark:bg-sky-400/20 dark:text-sky-300">
            <Calculator className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <span>程式試算結果（Python 確定性計算，與原文條文分離）</span>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-600/25 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-900 dark:border-emerald-700/50 dark:bg-emerald-950/50 dark:text-emerald-200">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>運算元已溯源</span>
        </span>
      </div>

      <div className="space-y-3">
        {calculations.map((calc) => {
          const isHighlighted = activeSourceN === calc.source_n;
          return (
            <div
              key={`${calc.source_n}-${calc.label}-${calc.expression}`}
              className={cn(
                "rounded-md border bg-card p-3.5 space-y-3 transition-colors",
                isHighlighted
                  ? "border-primary ring-1 ring-primary/40"
                  : "border-border"
              )}
            >
              {/* 標題與試算結果 */}
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h4 className="text-sm font-semibold text-foreground">
                  {calc.label}
                </h4>
                <div className="rounded-md bg-sky-600/10 px-2.5 py-1 font-mono text-lg font-bold text-sky-900 dark:bg-sky-400/15 dark:text-sky-200 tabular-nums">
                  {calc.formatted}
                </div>
              </div>

              {/* 算式 */}
              <div className="rounded-md border border-border bg-muted/45 px-3 py-2">
                <div className="text-[11px] font-medium text-muted-foreground">
                  確定性算式
                </div>
                <code className="mt-0.5 block break-all font-mono text-xs text-foreground tabular-nums">
                  {calc.expression} = {calc.formatted}
                </code>
              </div>

              {/* 運算元來源明細 */}
              {calc.inputs.length > 0 && (
                <div className="space-y-1.5">
                  <div className="text-[11px] font-medium text-muted-foreground">
                    運算元溯源明細
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {calc.inputs.map((inp) => (
                      <div
                        key={`${inp.from}-${inp.name}-${inp.value}`}
                        className="inline-flex items-center gap-1.5 rounded-md border border-border bg-secondary/50 px-2.5 py-1 text-xs tabular-nums"
                      >
                        <span className="font-medium text-foreground">
                          {inp.name}
                        </span>
                        <span className="font-mono text-foreground">
                          {inp.value.toLocaleString()}
                        </span>
                        <span
                          className={cn(
                            "rounded px-1.5 py-0.5 text-[10px] font-semibold",
                            inp.from === "question"
                              ? "bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-200"
                              : "bg-sky-100 text-sky-900 dark:bg-sky-900/50 dark:text-sky-200"
                          )}
                        >
                          {inp.from === "question"
                            ? "來自提問"
                            : `來自原文 [${calc.source_n}]`}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* 計算依據摘錄與引用膠囊 */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5 text-xs">
                <div className="flex min-w-0 flex-1 items-start gap-1.5 text-muted-foreground">
                  <Quote
                    className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-700 dark:text-sky-300"
                    aria-hidden="true"
                  />
                  <span className="leading-relaxed">
                    {calc.basis_quote || calc.source_title}
                  </span>
                </div>
                {calc.source_n > 0 && (
                  <InlineCitationGroup
                    sourceNumbers={[calc.source_n]}
                    allSources={allSources}
                    activeSourceN={activeSourceN}
                    onSelectSource={onSelectSource}
                    onOpenDocViewer={onOpenDocViewer}
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
