/**
 * TraceInspector — 移植自 21st Agent Elements `@21st/components/thinking-tool`（原作者：21st）
 * 來源網址：https://21st.collectui.pro/@21st/components/thinking-tool
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 移除動態 `<style>` DOM 寫入，改為結構化透明查核折疊面板（`@radix-ui/react-collapsible`）
 * - 呈現查詢字串與檢索範圍、RRF 混合檢索排名表（點擊編號觸發 `onFocusSource`）、送入模型段落清單、套用規則與程式檢查清單、分段耗時比例條與 Token 統計
 * - 數值欄位全面啟用 `tabular-nums`，互動元素高度 >= 28px 並具備 `:focus-visible`
 */

import * as React from "react";
import * as Collapsible from "@radix-ui/react-collapsible";
import {
  CheckCircle2,
  ChevronRight,
  Clock,
  Cpu,
  Database,
  Scale,
  Search,
} from "lucide-react";
import { IconBrain } from "@tabler/icons-react";
import { cn } from "@/lib/utils";
import type { SourcePassage, TraceInspectorProps } from "@/types/api";

const TIMING_LABELS: Record<string, { label: string; colorClass: string }> = {
  search: { label: "檢索", colorClass: "bg-teal-600 dark:bg-teal-400" },
  retrieval: { label: "混合檢索", colorClass: "bg-teal-600 dark:bg-teal-400" },
  rerank: { label: "精排", colorClass: "bg-indigo-600 dark:bg-indigo-400" },
  version: { label: "版本比對", colorClass: "bg-sky-600 dark:bg-sky-400" },
  versions: { label: "版本比對", colorClass: "bg-sky-600 dark:bg-sky-400" },
  conflict: { label: "矛盾比對", colorClass: "bg-orange-600 dark:bg-orange-400" },
  write: { label: "模型作答", colorClass: "bg-amber-600 dark:bg-amber-400" },
  generation: { label: "模型作答", colorClass: "bg-amber-600 dark:bg-amber-400" },
  check: { label: "引用核對", colorClass: "bg-emerald-600 dark:bg-emerald-400" },
  verify: { label: "引用核對", colorClass: "bg-emerald-600 dark:bg-emerald-400" },
  total: { label: "總耗時", colorClass: "bg-slate-600 dark:bg-slate-400" },
};

const FALLBACK_COLORS = [
  "bg-indigo-500",
  "bg-cyan-600",
  "bg-rose-500",
  "bg-violet-500",
];

function formatDuration(value: number): string {
  if (!Number.isFinite(value)) return "0.00s";
  if (value >= 100) {
    // 若後端以毫秒回傳則轉成秒
    return `${(value / 1000).toFixed(2)}s`;
  }
  return `${value.toFixed(2)}s`;
}

export function TraceInspector({
  trace,
  sources,
  timing,
  tokens,
  topScore,
  onFocusSource,
  defaultOpen = false,
}: TraceInspectorProps) {
  const [open, setOpen] = React.useState(defaultOpen);

  const rankedSources = React.useMemo<SourcePassage[]>(() => {
    const withRank = sources.filter((s) => s.rank !== null);
    return withRank.length > 0 ? withRank : sources;
  }, [sources]);

  const hasRerank = React.useMemo(
    () => rankedSources.some((s) => typeof s.rank?.rerank_rank === "number"),
    [rankedSources],
  );

  const timingEntries = React.useMemo(() => {
    const entries = Object.entries(timing).filter(
      ([k, v]) => k !== "total" && Number.isFinite(v) && v > 0,
    );
    const sum = entries.reduce((acc, [, v]) => acc + v, 0);
    return { entries, sum };
  }, [timing]);

  const totalTimingValue =
    typeof timing.total === "number" ? timing.total : timingEntries.sum;

  return (
    <Collapsible.Root
      open={open}
      onOpenChange={setOpen}
      className="rounded-xl border border-border bg-card shadow-xs"
    >
      <Collapsible.Trigger asChild>
        <button
          type="button"
          aria-expanded={open}
          className={cn(
            "flex min-h-[40px] w-full items-center justify-between gap-3 rounded-xl px-3.5 py-2 text-left transition-colors",
            "hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          )}
        >
          <div className="flex min-w-0 items-center gap-2">
            <IconBrain className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
            <span className="text-xs font-semibold text-foreground">
              查詢、RRF 檢索與程式核對過程
            </span>
            <span className="hidden sm:inline-block rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground tabular-nums">
              {trace.documents} 份文件・{trace.chunks} 段落・耗時{" "}
              {formatDuration(totalTimingValue)}
            </span>
          </div>

          <ChevronRight
            className={cn(
              "h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-150",
              open && "rotate-90",
            )}
            aria-hidden="true"
          />
        </button>
      </Collapsible.Trigger>

      <Collapsible.Content className="border-t border-border px-3.5 py-3.5 space-y-4">
        {/* 0. 雙層 Hybrid 路由決策橫幅 */}
        {trace.route && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-violet-200 bg-violet-50/70 px-3 py-2 text-xs text-violet-950 dark:border-violet-800/60 dark:bg-violet-950/40 dark:text-violet-100">
            <span className="rounded bg-violet-600 px-1.5 py-0.5 text-[10px] font-semibold text-white">
              雙層 Hybrid 路由
            </span>
            <span className="font-medium">{trace.route}</span>
          </div>
        )}

        {/* 0.5 Cross-Encoder 精排階段說明 */}
        {trace.rerank && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-indigo-200 bg-indigo-50/70 px-3 py-2 text-xs text-indigo-950 dark:border-indigo-800/60 dark:bg-indigo-950/40 dark:text-indigo-100">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                Cross-Encoder 精排
              </span>
              <span className="font-medium">{trace.rerank}</span>
            </div>
            {typeof timing.rerank === "number" && (
              <span className="font-mono text-[11px] text-indigo-700 dark:text-indigo-300 tabular-nums">
                {timing.rerank} ms
              </span>
            )}
          </div>
        )}

        {/* 1. 查詢字串與檢索範圍 */}
        <div className="grid grid-cols-1 gap-2 rounded-lg bg-muted/40 p-3 text-xs sm:grid-cols-3">
          <div className="sm:col-span-2">
            <div className="flex items-center gap-1.5 font-medium text-muted-foreground">
              <Search className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>實際檢索查詢字串</span>
            </div>
            <div className="mt-1 break-words font-mono text-xs text-foreground">
              {trace.query || "（無）"}
            </div>
          </div>
          <div className="tabular-nums">
            <div className="flex items-center gap-1.5 font-medium text-muted-foreground">
              <Database className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>檢索範圍與最高分</span>
            </div>
            <div className="mt-1 text-foreground">
              {trace.documents} 份文件 / {trace.chunks} 個段落
              {typeof topScore === "number" && (
                <span className="ml-1.5 text-muted-foreground">
                  (Top {topScore.toFixed(3)})
                </span>
              )}
            </div>
          </div>
        </div>

        {/* 2. RRF 混合檢索排名表格 */}
        {rankedSources.length > 0 && (
          <div>
            <h4 className="mb-2 text-xs font-semibold text-foreground">
              RRF 混合檢索排名明細
            </h4>
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full border-collapse text-left text-xs tabular-nums">
                <thead className="bg-muted/60 text-[11px] text-muted-foreground">
                  <tr>
                    <th className="px-2.5 py-2 font-medium">段落</th>
                    <th className="px-2.5 py-2 font-medium">檔名與章節</th>
                    <th className="px-2.5 py-2 font-medium text-right">向量名次 / 分數</th>
                    <th className="px-2.5 py-2 font-medium text-right">BM25 名次</th>
                    <th className="px-2.5 py-2 font-medium text-right">RRF</th>
                    {hasRerank && (
                      <th className="px-2.5 py-2 font-medium text-right">精排名次 / 分數</th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border bg-card">
                  {rankedSources.map((s) => (
                    <tr
                      key={`${s.n}-${s.index}`}
                      className="hover:bg-muted/35 transition-colors"
                    >
                      <td className="px-2.5 py-1.5">
                        <button
                          type="button"
                          onClick={() => onFocusSource?.(s.n)}
                          aria-label={`跳至第 ${s.n} 號來源段落`}
                          className={cn(
                            "inline-flex min-h-[28px] min-w-[36px] items-center justify-center rounded border border-border bg-secondary/70 px-2 font-mono text-[11px] font-semibold text-primary transition-colors",
                            "hover:border-primary hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          )}
                        >
                          [{s.n}]
                        </button>
                      </td>
                      <td className="max-w-[260px] px-2.5 py-1.5">
                        <div className="truncate font-medium text-foreground">
                          {s.filename}
                        </div>
                        {s.heading && (
                          <div className="truncate text-[11px] text-muted-foreground">
                            {s.heading}
                          </div>
                        )}
                      </td>
                      <td className="px-2.5 py-1.5 text-right text-foreground">
                        {s.rank
                          ? `#${s.rank.vector_rank} (${s.rank.vector_score.toFixed(3)})`
                          : "—"}
                      </td>
                      <td className="px-2.5 py-1.5 text-right text-foreground">
                        {s.rank?.bm25_rank ? `#${s.rank.bm25_rank}` : "—"}
                      </td>
                      <td className="px-2.5 py-1.5 text-right font-mono font-medium text-primary">
                        {s.rank ? s.rank.rrf.toFixed(4) : "—"}
                      </td>
                      {hasRerank && (
                        <td className="px-2.5 py-1.5 text-right font-mono text-indigo-700 dark:text-indigo-300">
                          {typeof s.rank?.rerank_rank === "number"
                            ? `#${s.rank.rerank_rank}${
                                typeof s.rank.rerank_score === "number"
                                  ? ` (${s.rank.rerank_score.toFixed(4)})`
                                  : ""
                              }`
                            : "—"}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 3. 送入模型段落清單 */}
        {trace.sent_to_model.length > 0 && (
          <div>
            <h4 className="mb-1.5 text-xs font-semibold text-foreground">
              送入本機模型作答段落
            </h4>
            <div className="flex flex-wrap gap-1.5">
              {trace.sent_to_model.map((n) => (
                <button
                  key={n}
                  type="button"
                  onClick={() => onFocusSource?.(n)}
                  aria-label={`聚焦送入模型的第 ${n} 號段落`}
                  className="inline-flex min-h-[28px] items-center rounded-md border border-border bg-muted/50 px-2.5 font-mono text-xs font-medium text-foreground hover:border-primary/60 hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring tabular-nums"
                >
                  [{n}]
                </button>
              ))}
            </div>
          </div>
        )}

        {/* 4. 套用規則與程式檢查清單 */}
        {(trace.rules.length > 0 || trace.checks.length > 0) && (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="rounded-lg border border-border p-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <Scale className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                <span>套用版本與推論規則</span>
              </div>
              {trace.rules.length > 0 ? (
                <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
                  {trace.rules.map((rule, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
                      <span>{rule}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-muted-foreground">未觸發特殊版本覆蓋規則</p>
              )}
            </div>

            <div className="rounded-lg border border-border p-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <CheckCircle2
                  className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400"
                  aria-hidden="true"
                />
                <span>程式逐句核對檢查</span>
              </div>
              {trace.checks.length > 0 ? (
                <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
                  {trace.checks.map((chk, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <CheckCircle2
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400"
                        aria-hidden="true"
                      />
                      <span>{chk}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-muted-foreground">無額外核對項目</p>
              )}
            </div>
          </div>
        )}

        {/* 5. 分段耗時視覺比例條與 Token 統計 */}
        <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-muted/25 p-3 md:grid-cols-3">
          <div className="md:col-span-2">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-foreground">
                <Clock className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                <span>分段耗時比例</span>
              </span>
              <span className="text-muted-foreground tabular-nums">
                總計 {formatDuration(totalTimingValue)}
              </span>
            </div>

            {timingEntries.entries.length > 0 && timingEntries.sum > 0 ? (
              <>
                <div
                  className="mt-2 flex h-2.5 w-full overflow-hidden rounded-full bg-muted"
                  role="img"
                  aria-label="各階段耗時比例條"
                >
                  {timingEntries.entries.map(([key, val], idx) => {
                    const pct = Math.max(2, (val / timingEntries.sum) * 100);
                    const meta = TIMING_LABELS[key];
                    const barColor =
                      meta?.colorClass ??
                      FALLBACK_COLORS[idx % FALLBACK_COLORS.length];
                    return (
                      <div
                        key={key}
                        style={{ width: `${pct}%` }}
                        title={`${meta?.label ?? key}: ${formatDuration(val)}`}
                        className={cn("h-full", barColor)}
                      />
                    );
                  })}
                </div>
                <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-muted-foreground tabular-nums">
                  {timingEntries.entries.map(([key, val], idx) => {
                    const meta = TIMING_LABELS[key];
                    const dotColor =
                      meta?.colorClass ??
                      FALLBACK_COLORS[idx % FALLBACK_COLORS.length];
                    return (
                      <span key={key} className="inline-flex items-center gap-1.5">
                        <span className={cn("h-2 w-2 rounded-full", dotColor)} />
                        <span>
                          {meta?.label ?? key}: {formatDuration(val)}
                        </span>
                      </span>
                    );
                  })}
                </div>
              </>
            ) : (
              <div className="mt-2 text-xs text-muted-foreground tabular-nums">
                總耗時：{formatDuration(totalTimingValue)}
              </div>
            )}
          </div>

          <div className="flex flex-col justify-center rounded-md border border-border bg-card px-3 py-2 text-xs tabular-nums">
            <div className="flex items-center gap-1.5 font-semibold text-foreground">
              <Cpu className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Token 用量</span>
            </div>
            <div className="mt-1.5 flex items-center justify-between text-muted-foreground">
              <span>輸入 Input</span>
              <span className="font-mono font-semibold text-foreground">
                {tokens.input.toLocaleString()}
              </span>
            </div>
            <div className="mt-0.5 flex items-center justify-between text-muted-foreground">
              <span>輸出 Output</span>
              <span className="font-mono font-semibold text-foreground">
                {tokens.output.toLocaleString()}
              </span>
            </div>
          </div>
        </div>
      </Collapsible.Content>
    </Collapsible.Root>
  );
}
