// AnswerView：中欄主內容。依狀態顯示空白引導、查詢進度、錯誤或完成的回答（四種判定各有對應區塊）。
import { useMemo } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  FileUp,
  GitCompare,
  Info,
  MinusCircle,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { buildContextualFollowUps } from "@/lib/follow-ups";
import { PromptSuggestion } from "@/components/ai/prompt-suggestion";
import { SearchProgress } from "@/components/ai/search-progress";
import { SourcesSummary } from "@/components/ai/sources-summary";
import type { QaSessionEntry } from "@/hooks/useDocQa";
import type { AskResult, AskStage, AnswerStatus, KbInfo } from "@/types/api";
import { ConflictResultBody } from "./conflict-result-body";
import { GroundedResultBody } from "./grounded-result-body";
import { InsufficientResultBody } from "./insufficient-result-body";
import { VersionResultBody } from "./version-result-body";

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
  AnswerStatus,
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

function StatusBadge({ status, label }: { status: AnswerStatus; label: string }) {
  const cfg = STATUS_BADGE_MAP[status];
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
        <span>{label || cfg.label}</span>
      </span>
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
  const showEmptyState = !isAsking && !activeResult && !askError;

  const followUps = useMemo(
    () => (activeResult ? buildContextualFollowUps(activeResult) : []),
    [activeResult]
  );

  // 螢幕報讀器只朗讀這段簡短狀態，不會把整份回答內容逐字念出
  const liveStatus = isAsking
    ? `查詢中：${stageMessage || "準備查詢知識庫"}`
    : activeResult
      ? `回答完成：${activeResult.label || STATUS_BADGE_MAP[activeResult.status].label}`
      : "";

  const bodyProps = activeResult
    ? { result: activeResult, activeSourceN, onSelectSource, onOpenDocViewer }
    : null;

  return (
    <div className="flex-1 overflow-y-auto px-4 py-4 md:px-6">
      <p className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {liveStatus}
      </p>
      <div className="mx-auto max-w-3xl space-y-4">
        {/* 同一工作階段累積多筆提問時的紀錄切換列 */}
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

        {/* 空白起始狀態 */}
        {showEmptyState && (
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

        {/* 問答串流進度狀態 */}
        {isAsking && (
          <div className="space-y-3">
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

        {/* 提問錯誤狀態 */}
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

        {/* 完成的回答 */}
        {!isAsking && activeResult && bodyProps && (
          <div className="space-y-4">
            {/* 使用者提問、追問改寫說明與判定徽章 */}
            <div className="space-y-2">
              <div className="rounded-lg border border-border bg-secondary/60 px-4 py-2.5 text-[15px] font-medium text-foreground">
                {activeResult.question}
              </div>

              {activeResult.standalone_question &&
                activeResult.standalone_question !== activeResult.question && (
                  <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>追問已理解為：{activeResult.standalone_question}</span>
                  </p>
                )}

              <StatusBadge status={activeResult.status} label={activeResult.label} />
            </div>

            {activeResult.status === "grounded" && <GroundedResultBody {...bodyProps} />}

            {activeResult.status === "version" && (
              <VersionResultBody
                {...bodyProps}
                onOpenDocByFilename={onOpenDocByFilename}
              />
            )}

            {activeResult.status === "conflict" && (
              <ConflictResultBody
                {...bodyProps}
                onFocusConflictDocs={onFocusConflictDocs}
              />
            )}

            {activeResult.status === "insufficient" && (
              <InsufficientResultBody {...bodyProps} />
            )}

            {/* 補充說明 */}
            {activeResult.notes.length > 0 && (
              <div className="space-y-1 rounded-lg border border-border bg-muted/40 px-3.5 py-2.5 text-xs text-muted-foreground">
                {activeResult.notes.map((note) => (
                  <p key={note} className="flex items-start gap-1.5">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>註：{note}</span>
                  </p>
                ))}
              </div>
            )}

            {/* 引用來源彙整 */}
            {activeResult.sources.length > 0 && (
              <SourcesSummary
                sources={activeResult.sources}
                activeSourceN={activeSourceN}
                onSelectSource={onSelectSource}
                onOpenRightDrawer={onOpenRightDrawer}
              />
            )}

            {/* 依回答狀態產生的追問建議 */}
            <div className="pt-1">
              <PromptSuggestion
                variant="pills"
                followUps={followUps}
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
