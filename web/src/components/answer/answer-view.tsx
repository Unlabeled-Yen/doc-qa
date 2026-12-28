import * as Tabs from "@radix-ui/react-tabs";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  FileUp,
  GitCompare,
  History,
  Info,
  Layers,
  MinusCircle,
  Scale,
  SearchX,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { CalculatorCard } from "@/components/ai/calculator-card";
import { InlineCitationGroup } from "@/components/ai/inline-citation";
import { PromptSuggestion } from "@/components/ai/prompt-suggestion";
import { SearchProgress } from "@/components/ai/search-progress";
import { SourcesSummary } from "@/components/ai/sources-summary";
import { TraceInspector } from "@/components/ai/trace-inspector";
import { VersionTimeline } from "@/components/ui/version-timeline";
import type { QaSessionEntry } from "@/hooks/useDocQa";
import type {
  AnswerSentence,
  AskResult,
  AskStage,
  EpistemicStatus,
  KbInfo,
  SourcePassage,
  VersionChange,
  VersionChangeItem,
} from "@/types/api";
import { ClauseDiff } from "./clause-diff";

export interface AnswerViewProps {
  info: KbInfo | null;
  docCount: number;
  sessions: QaSessionEntry[];
  activeSessionId: string | null;
  onSelectSession: (id: string) => void;
  activeResult: AskResult | null;
  isAsking: boolean;
  askingQuestion: string | null;
  currentStage: AskStage | null;
  stageMessage: string;
  elapsedSeconds: number;
  askError: string | null;
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
  onOpenDocByFilename: (filename: string, page?: number | null) => void;
  onSelectQuestion: (question: string, asNewTopic?: boolean) => void;
  onTriggerUpload: () => void;
  onFocusConflictDocs: (docIds: number[]) => void;
  onOpenRightDrawer: () => void;
}

const STATUS_BADGE_MAP: Record<
  EpistemicStatus,
  { label: string; className: string; Icon: typeof CheckCircle2 }
> = {
  grounded: {
    label: "有依據",
    className:
      "bg-[#dcefe3] text-[#175232] border-[#175232]/20 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-800/60",
    Icon: CheckCircle2,
  },
  version: {
    label: "版本差異",
    className:
      "bg-[#dde8f7] text-[#1c447c] border-[#1c447c]/20 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-800/60",
    Icon: GitCompare,
  },
  conflict: {
    label: "內容矛盾",
    className:
      "bg-[#fbe4d5] text-[#823909] border-[#823909]/20 dark:bg-orange-950/60 dark:text-orange-200 dark:border-orange-800/60",
    Icon: AlertTriangle,
  },
  insufficient: {
    label: "資料不足",
    className:
      "bg-[#e4e7e6] text-[#3b4745] border-[#3b4745]/20 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700",
    Icon: MinusCircle,
  },
};

function buildContextualFollowUps(result: AskResult): string[] {
  const firstTitle = result.sources[0]?.title;
  if (result.status === "version") {
    const target = result.changes[0]?.title || firstTitle;
    return [
      target
        ? `請說明《${target}》除了這次變更外還有哪些適用條件？`
        : "這項規定的適用對象與申請流程是什麼？",
      "這次調整的生效日期與過渡期規定為何？",
      "若在公告日前已發生的案件該適用舊版還是新版？",
    ];
  }
  if (result.status === "conflict") {
    return [
      "這兩份文件的發文文號與生效或公告日期分別是什麼？",
      "知識庫中還有其他相關補充公告或會議紀錄嗎？",
    ];
  }
  if (result.status === "insufficient") {
    return [
      firstTitle
        ? `《${firstTitle}》實際有規定哪些相關標準？`
        : "知識庫裡目前有哪些相關類別的文件？",
      "如果要補充這項規定，建議提供哪類文件？",
    ];
  }
  return [
    firstTitle
      ? `請整理《${firstTitle}》的申請資格與注意事項`
      : "這項規定有例外條款或上限限制嗎？",
    "有相關的表單、佐證文件或核簽層級要求嗎？",
  ];
}

interface SentenceListProps {
  sentences: AnswerSentence[];
  allSources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
}

function SentenceList({
  sentences,
  allSources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: SentenceListProps) {
  return (
    <div className="space-y-2.5 text-[16px] leading-[1.68] text-foreground tabular-nums">
      {sentences.map((s, idx) => {
        const hasCaveat = s.uncited || s.unsupported.length > 0;
        const isHighlightedBySource =
          activeSourceN !== null && s.sources.includes(activeSourceN);

        return (
          <div
            key={idx}
            className={cn(
              "rounded-md transition-colors",
              isHighlightedBySource &&
                "bg-primary/10 px-2 py-1 -mx-2 ring-1 ring-primary/40",
              hasCaveat &&
                !isHighlightedBySource &&
                "border-l-2 border-amber-500 bg-amber-50/70 px-2.5 py-1.5 dark:bg-amber-950/30"
            )}
          >
            <p className="inline font-medium">
              <span>{s.text}</span>
              {s.sources.length > 0 && (
                <span className="ml-1 inline-flex align-baseline">
                  <InlineCitationGroup
                    sourceNumbers={s.sources}
                    allSources={allSources}
                    activeSourceN={activeSourceN}
                    onSelectSource={onSelectSource}
                    onOpenDocViewer={onOpenDocViewer}
                  />
                </span>
              )}
            </p>
            {hasCaveat && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-amber-900 dark:text-amber-200">
                <AlertTriangle
                  className="h-3.5 w-3.5 shrink-0"
                  aria-hidden="true"
                />
                {s.uncited && <span>無來源依據，請勿直接採用</span>}
                {s.unsupported.length > 0 && (
                  <span>
                    數值／日期核對未命中來源：{s.unsupported.join("、")}
                  </span>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

interface PartitionedChange {
  change: VersionChange;
  item: VersionChangeItem;
  score: number;
}

function extractNumbers(s: string): Set<string> {
  const matches = s.replace(/,/g, "").match(/\d+(?:\.\d+)?/g) ?? [];
  return new Set(matches);
}

function extractBigrams(s: string): Set<string> {
  const clean = s.replace(/[^\u4e00-\u9fffA-Za-z0-9]/g, "");
  const out = new Set<string>();
  for (let i = 0; i < clean.length - 1; i++) {
    out.add(clean.slice(i, i + 2));
  }
  return out;
}

function VersionResultBody({
  result,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
  onOpenDocByFilename,
}: {
  result: AskResult;
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
  onOpenDocByFilename: (filename: string, page?: number | null) => void;
}) {
  const answerText = `${result.question} ${result.standalone_question} ${result.sentences
    .map((s) => s.text)
    .join(" ")}`;
  const answerNums = extractNumbers(answerText);
  const qBigrams = extractBigrams(`${result.question} ${result.standalone_question}`);

  const allDiffs: PartitionedChange[] = [];
  const secondary: PartitionedChange[] = [];

  for (const change of result.changes) {
    for (const item of change.items) {
      if (item.old.trim() === item.new.trim()) {
        secondary.push({ change, item, score: -1 });
        continue;
      }
      const oldNums = extractNumbers(item.old);
      const newNums = extractNumbers(item.new);
      const changedNums = new Set<string>();
      for (const n of oldNums) if (!newNums.has(n)) changedNums.add(n);
      for (const n of newNums) if (!oldNums.has(n)) changedNums.add(n);

      let numHit = 0;
      for (const n of changedNums) {
        if (answerNums.has(n)) numHit += 10;
      }
      const itemBigrams = extractBigrams(`${item.old} ${item.new}`);
      let bigramHit = 0;
      for (const bg of qBigrams) {
        if (itemBigrams.has(bg)) bigramHit += 1;
      }
      const sameNumericValueOnlyReword =
        oldNums.size > 0 && changedNums.size === 0;
      const score = numHit + bigramHit - (sameNumericValueOnlyReword ? 6 : 0);
      allDiffs.push({ change, item, score });
    }
  }

  allDiffs.sort((a, b) => b.score - a.score);
  const hasHighSignal = allDiffs.some((d) => d.score >= 8);
  const substantive: PartitionedChange[] = [];
  for (const d of allDiffs) {
    if (!hasHighSignal || d.score >= 4) {
      substantive.push(d);
    } else {
      secondary.push(d);
    }
  }
  const unchanged = secondary;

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

      {/* Three-Tab Progressive Disclosure */}
      <Tabs.Root defaultValue="diff" className="space-y-3">
        <Tabs.List
          aria-label="版本差異檢視分頁"
          className="inline-flex w-full flex-wrap gap-1 rounded-lg border border-border bg-muted/60 p-1"
        >
          <Tabs.Trigger
            value="diff"
            className="inline-flex min-h-[32px] flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium text-muted-foreground transition-colors data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
            <span>條文變更對照</span>
            <span className="tabular-nums rounded-full bg-muted px-1.5 text-[11px]">
              {substantive.length}
            </span>
          </Tabs.Trigger>
          <Tabs.Trigger
            value="timeline"
            className="inline-flex min-h-[32px] flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium text-muted-foreground transition-colors data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            <span>版本演進時間軸</span>
            <span className="tabular-nums rounded-full bg-muted px-1.5 text-[11px]">
              {result.timeline.length}
            </span>
          </Tabs.Trigger>
          <Tabs.Trigger
            value="trace"
            className="inline-flex min-h-[32px] flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium text-muted-foreground transition-colors data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Layers className="h-3.5 w-3.5" aria-hidden="true" />
            <span>查詢與核對過程</span>
          </Tabs.Trigger>
        </Tabs.List>

        <Tabs.Content value="diff" className="space-y-3 focus:outline-none">
          {substantive.length > 0 ? (
            substantive.map(({ change, item }, idx) => (
              <ClauseDiff
                key={`sub-${idx}`}
                oldLabel={change.old_label}
                newLabel={change.new_label}
                oldText={item.old}
                newText={item.new}
                oldSources={change.old_sources}
                newSources={change.new_sources}
                allSources={result.sources}
                activeSourceN={activeSourceN}
                onSelectSource={onSelectSource}
                onOpenDocViewer={onOpenDocViewer}
                rule={change.rule}
              />
            ))
          ) : (
            <div className="rounded-lg border border-border bg-card p-3 text-xs text-muted-foreground">
              本次版本比對未檢出字詞差異項目，請查看「版本演進時間軸」了解規範效力關係。
            </div>
          )}

          {unchanged.length > 0 && (
            <details className="rounded-lg border border-border bg-muted/30 p-2.5">
              <summary className="flex min-h-[28px] cursor-pointer list-none items-center justify-between text-xs font-medium text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded">
                <span className="inline-flex items-center gap-1.5">
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                  展開同份規範／公告其餘 {unchanged.length} 條附帶對照
                </span>
              </summary>
              <div className="mt-2.5 space-y-2.5">
                {unchanged.map(({ change, item }, idx) => (
                  <ClauseDiff
                    key={`unch-${idx}`}
                    oldLabel={change.old_label}
                    newLabel={change.new_label}
                    oldText={item.old}
                    newText={item.new}
                    oldSources={change.old_sources}
                    newSources={change.new_sources}
                    allSources={result.sources}
                    activeSourceN={activeSourceN}
                    onSelectSource={onSelectSource}
                    onOpenDocViewer={onOpenDocViewer}
                    rule={change.rule}
                  />
                ))}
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

export function AnswerView({
  info,
  docCount,
  sessions,
  activeSessionId,
  onSelectSession,
  activeResult,
  isAsking,
  askingQuestion,
  currentStage,
  stageMessage,
  elapsedSeconds,
  askError,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
  onOpenDocByFilename,
  onSelectQuestion,
  onTriggerUpload,
  onFocusConflictDocs,
  onOpenRightDrawer,
}: AnswerViewProps) {
  const showEmptyWayfinder = !isAsking && !activeResult && !askError;

  return (
    <div className="flex-1 overflow-y-auto px-4 py-4 md:px-6">
      <div className="mx-auto max-w-3xl space-y-4">
        {/* Session switcher when multiple questions have been asked */}
        {sessions.length > 1 && !isAsking && (
          <nav
            aria-label="本次工作階段提問紀錄"
            className="flex items-center gap-1.5 overflow-x-auto pb-1 text-xs"
          >
            <span className="shrink-0 text-muted-foreground">紀錄：</span>
            {sessions.map((s, idx) => {
              const active = s.id === activeSessionId;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => onSelectSession(s.id)}
                  title={s.result.question}
                  className={cn(
                    "inline-flex min-h-[28px] max-w-[200px] shrink-0 items-center gap-1 rounded-full border px-2.5 py-0.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-card text-foreground hover:bg-accent"
                  )}
                >
                  <span className="tabular-nums opacity-75">#{idx + 1}</span>
                  <span className="truncate">{s.result.question}</span>
                </button>
              );
            })}
          </nav>
        )}

        {/* Empty State */}
        {showEmptyWayfinder && (
          <div className="space-y-5 py-4">
            {docCount > 0 ? (
              <>
                <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Sparkles
                        className="h-5 w-5 text-primary"
                        aria-hidden="true"
                      />
                      <h2 className="text-base font-semibold text-foreground">
                        證據優先查證工作台已就緒
                      </h2>
                    </div>
                    <div className="flex items-center gap-2 text-xs text-muted-foreground tabular-nums">
                      <span>{info?.name ?? "目前知識庫"}</span>
                      <span>・</span>
                      <span>{info?.doc_count ?? docCount} 份文件</span>
                      {typeof info?.active_chunk_count === "number" && (
                        <>
                          <span>・</span>
                          <span>{info.active_chunk_count} 個有效段落</span>
                        </>
                      )}
                    </div>
                  </div>
                  <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
                    每句回答皆經過混合檢索、版本撤回規則比對與數值逐句核對。請點選下方四種情境範例立即體驗，或在底部輸入框自行提問。
                  </p>
                </div>

                {info?.starters && info.starters.length > 0 && (
                  <PromptSuggestion
                    variant="gallery"
                    starters={info.starters}
                    onSelect={(q: string) => onSelectQuestion(q, true)}
                    disabled={isAsking}
                  />
                )}
              </>
            ) : (
              <div className="rounded-xl border border-dashed border-border bg-card p-8 text-center shadow-sm">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
                  <FileUp className="h-6 w-6" aria-hidden="true" />
                </div>
                <h2 className="text-base font-semibold text-foreground">
                  目前知識庫尚未匯入文件
                </h2>
                <p className="mx-auto mt-1.5 max-w-md text-sm text-muted-foreground leading-relaxed">
                  匯入 PDF、Markdown 或純文字規章後，系統會自動建立向量與關鍵字混合索引，並辨識版本號、生效日期與修改／撤回關係。
                </p>
                <button
                  type="button"
                  onClick={onTriggerUpload}
                  className="mt-4 inline-flex min-h-[36px] items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <FileUp className="h-4 w-4" aria-hidden="true" />
                  選擇檔案匯入
                </button>
              </div>
            )}
          </div>
        )}

        {/* Streaming State */}
        {isAsking && (
          <div className="space-y-3" aria-live="polite">
            {askingQuestion && (
              <div className="rounded-lg border border-border bg-secondary/60 px-4 py-3 text-sm font-medium text-foreground">
                {askingQuestion}
              </div>
            )}
            <SearchProgress
              currentStage={currentStage}
              stageMessage={stageMessage}
              elapsedSeconds={elapsedSeconds}
              docCount={info?.doc_count ?? docCount}
              chunkCount={info?.active_chunk_count}
            />
          </div>
        )}

        {/* Error State */}
        {!isAsking && askError && (
          <div className="space-y-3" role="alert">
            {askingQuestion && (
              <div className="rounded-lg border border-border bg-secondary/60 px-4 py-3 text-sm font-medium text-foreground">
                {askingQuestion}
              </div>
            )}
            <div className="flex items-start gap-2.5 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
              <AlertCircle
                className="mt-0.5 h-4 w-4 shrink-0"
                aria-hidden="true"
              />
              <div className="space-y-2">
                <p className="font-medium">{askError}</p>
                {askingQuestion && (
                  <button
                    type="button"
                    onClick={() => onSelectQuestion(askingQuestion, false)}
                    className="inline-flex min-h-[28px] items-center rounded border border-destructive/40 bg-card px-2.5 py-1 text-xs font-medium text-destructive hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    重新嘗試提問
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Completed Epistemic Result */}
        {!isAsking && activeResult && (
          <div className="space-y-4" aria-live="polite">
            {/* User question + Shared Vision rewrite notice + Status Badge */}
            <div className="space-y-2">
              <div className="rounded-lg border border-border bg-secondary/60 px-4 py-2.5 text-[15px] font-medium text-foreground">
                {activeResult.question}
              </div>

              {activeResult.standalone_question &&
                activeResult.standalone_question !== activeResult.question && (
                  <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>
                      追問已理解為：{activeResult.standalone_question}
                    </span>
                  </p>
                )}

              {(() => {
                const cfg = STATUS_BADGE_MAP[activeResult.status];
                const Icon = cfg.Icon;
                return (
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-md border px-3 py-1 text-xs font-bold",
                        cfg.className
                      )}
                    >
                      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{activeResult.label || cfg.label}</span>
                    </span>
                  </div>
                );
              })()}
            </div>

            {/* Epistemic State 1: Grounded */}
            {activeResult.status === "grounded" && (
              <div className="space-y-4">
                <div className="rounded-lg border border-border bg-card p-4 shadow-sm">
                  <SentenceList
                    sentences={activeResult.sentences}
                    allSources={activeResult.sources}
                    activeSourceN={activeSourceN}
                    onSelectSource={onSelectSource}
                    onOpenDocViewer={onOpenDocViewer}
                  />
                </div>
                {activeResult.calculations &&
                  activeResult.calculations.length > 0 && (
                    <CalculatorCard
                      calculations={activeResult.calculations}
                      allSources={activeResult.sources}
                      activeSourceN={activeSourceN}
                      onSelectSource={onSelectSource}
                      onOpenDocViewer={onOpenDocViewer}
                    />
                  )}
                <TraceInspector
                  trace={activeResult.trace}
                  sources={activeResult.sources}
                  timing={activeResult.timing}
                  tokens={activeResult.tokens}
                  topScore={activeResult.top_score}
                  onFocusSource={onSelectSource}
                  defaultOpen={false}
                />
              </div>
            )}

            {/* Epistemic State 2: Version */}
            {activeResult.status === "version" && (
              <VersionResultBody
                result={activeResult}
                activeSourceN={activeSourceN}
                onSelectSource={onSelectSource}
                onOpenDocViewer={onOpenDocViewer}
                onOpenDocByFilename={onOpenDocByFilename}
              />
            )}

            {/* Epistemic State 3: Conflict */}
            {activeResult.status === "conflict" && (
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

                {activeResult.conflicts.map((pair, idx) => {
                  const pairDocIds = pair
                    .map((side) =>
                      activeResult.sources.find((s) => s.n === side.source)
                        ?.doc_id
                    )
                    .filter((id): id is number => typeof id === "number");

                  return (
                    <div key={idx} className="space-y-2.5">
                      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                        {pair.map((side, sIdx) => {
                          const isHighlighted = activeSourceN === side.source;
                          return (
                            <div
                              key={sIdx}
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
                                  allSources={activeResult.sources}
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
                  trace={activeResult.trace}
                  sources={activeResult.sources}
                  timing={activeResult.timing}
                  tokens={activeResult.tokens}
                  topScore={activeResult.top_score}
                  onFocusSource={onSelectSource}
                  defaultOpen={false}
                />
              </div>
            )}

            {/* Epistemic State 4: Insufficient */}
            {activeResult.status === "insufficient" && (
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
                      {activeResult.missing && (
                        <p className="text-sm text-foreground">
                          <span className="font-medium text-muted-foreground">
                            缺少資訊：
                          </span>
                          {activeResult.missing}
                        </p>
                      )}
                    </div>
                  </div>

                  {activeResult.sources.length > 0 && (
                    <div className="border-t border-border pt-2.5 space-y-1.5">
                      <div className="text-xs font-medium text-muted-foreground">
                        最接近的 {Math.min(3, activeResult.sources.length)} 個段落：
                      </div>
                      <div className="space-y-1.5">
                        {activeResult.sources.slice(0, 3).map((s) => (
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
                              allSources={activeResult.sources}
                              activeSourceN={activeSourceN}
                              onSelectSource={onSelectSource}
                              onOpenDocViewer={onOpenDocViewer}
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {activeResult.searched.length > 0 && (
                    <div className="border-t border-border pt-2.5 text-xs text-muted-foreground">
                      <p>
                        已查詢{" "}
                        <span className="tabular-nums font-medium text-foreground">
                          {activeResult.searched.length}
                        </span>{" "}
                        份文件：
                        {activeResult.searched.slice(0, 12).join("、")}
                        {activeResult.searched.length > 12 ? "…" : ""}
                      </p>
                      {activeResult.searched.length > 12 && (
                        <details className="mt-1">
                          <summary className="cursor-pointer text-primary hover:underline">
                            展開完整已查詢文件清單（{activeResult.searched.length} 份）
                          </summary>
                          <p className="mt-1 leading-relaxed text-foreground">
                            {activeResult.searched.join("、")}
                          </p>
                        </details>
                      )}
                    </div>
                  )}
                </div>

                <TraceInspector
                  trace={activeResult.trace}
                  sources={activeResult.sources}
                  timing={activeResult.timing}
                  tokens={activeResult.tokens}
                  topScore={activeResult.top_score}
                  onFocusSource={onSelectSource}
                  defaultOpen={false}
                />
              </div>
            )}

            {/* Notes */}
            {activeResult.notes.length > 0 && (
              <div className="space-y-1 rounded-lg border border-border bg-muted/40 px-3.5 py-2.5 text-xs text-muted-foreground">
                {activeResult.notes.map((note, idx) => (
                  <p key={idx} className="flex items-start gap-1.5">
                    <Info
                      className="mt-0.5 h-3.5 w-3.5 shrink-0"
                      aria-hidden="true"
                    />
                    <span>註：{note}</span>
                  </p>
                ))}
              </div>
            )}

            {/* Sources Summary Bar */}
            {activeResult.sources.length > 0 && (
              <SourcesSummary
                sources={activeResult.sources}
                activeSourceN={activeSourceN}
                onSelectSource={onSelectSource}
                onOpenRightDrawer={onOpenRightDrawer}
              />
            )}

            {/* Contextual Follow-up Suggestions */}
            <div className="pt-1">
              <PromptSuggestion
                variant="pills"
                followUps={buildContextualFollowUps(activeResult)}
                onSelect={(q: string) => onSelectQuestion(q, false)}
                disabled={isAsking}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
