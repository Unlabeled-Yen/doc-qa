/**
 * ComposerBar — 移植自 21st Agent Elements `@21st/components/input-bar`（原作者：21st）
 * 來源網址：https://21st.collectui.pro/@21st/components/input-bar
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 結合 `PromptInput` 與規格書 Editable Memory 設計
 * - 頂部提供分段模式切換：`接續追問（帶入前文）` vs `獨立新題`
 * - `history.length > 0` 時列出可單顆點 `×` 移除的前文脈絡膠囊（Context Pills）
 * - 提供「清空對話」與「匯入文件」快捷鈕，所有按鈕高度 >= 28px（送出鈕 >= 36px）且具 `:focus-visible`
 */

import * as React from "react";
import {
  ArrowUp,
  History,
  Loader2,
  MessageSquarePlus,
  Paperclip,
  RotateCcw,
  Sparkles,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { PromptInput } from "@/components/ai/prompt-input";
import type { ComposerBarProps } from "@/types/api";

export function ComposerBar({
  value,
  onChange,
  onSubmit,
  onResetConversation,
  onTriggerUpload,
  history,
  onRemoveHistoryItem,
  followUpMode,
  onFollowUpModeChange,
  isAsking,
  disabled = false,
}: ComposerBarProps) {
  const canSend = Boolean(value.trim()) && !isAsking && !disabled;
  const hasHistory = history.length > 0;

  return (
    <section
      aria-label="提問與對話脈絡工作列"
      className="rounded-2xl border border-border bg-card/95 p-3 shadow-sm"
    >
      {/* 模式分段切換與快捷操作 */}
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <div
          role="group"
          aria-label="對話模式切換"
          className="inline-flex rounded-lg border border-border bg-muted/60 p-0.5"
        >
          <button
            type="button"
            disabled={isAsking}
            onClick={() => onFollowUpModeChange(true)}
            aria-pressed={followUpMode}
            className={cn(
              "inline-flex min-h-[28px] items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              followUpMode
                ? "bg-card text-foreground shadow-xs"
                : "text-muted-foreground hover:text-foreground",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
          >
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            <span>接續追問（帶入前文）</span>
          </button>

          <button
            type="button"
            disabled={isAsking}
            onClick={() => onFollowUpModeChange(false)}
            aria-pressed={!followUpMode}
            className={cn(
              "inline-flex min-h-[28px] items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              !followUpMode
                ? "bg-card text-foreground shadow-xs"
                : "text-muted-foreground hover:text-foreground",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
          >
            <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>獨立新題</span>
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          {onTriggerUpload && (
            <button
              type="button"
              disabled={disabled || isAsking}
              onClick={onTriggerUpload}
              aria-label="匯入文件"
              className={cn(
                "inline-flex min-h-[28px] items-center gap-1.5 rounded-md border border-border bg-background px-2.5 text-xs font-medium text-foreground transition-colors",
                "hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                "disabled:cursor-not-allowed disabled:opacity-50",
              )}
            >
              <Paperclip className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>匯入文件</span>
            </button>
          )}

          <button
            type="button"
            disabled={isAsking || (!hasHistory && !value)}
            onClick={onResetConversation}
            aria-label="清空對話與前文脈絡"
            className={cn(
              "inline-flex min-h-[28px] items-center gap-1.5 rounded-md border border-border bg-background px-2.5 text-xs font-medium text-muted-foreground transition-colors",
              "hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              "disabled:cursor-not-allowed disabled:opacity-45",
            )}
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>清空對話</span>
          </button>
        </div>
      </div>

      {/* 可見且可單顆移除的前文脈絡膠囊（Editable Memory） */}
      {hasHistory && (
        <div
          className={cn(
            "mb-2.5 rounded-lg border border-border/80 bg-muted/40 px-2.5 py-2 transition-opacity",
            !followUpMode && "opacity-65",
          )}
        >
          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <span className="inline-flex items-center gap-1 font-medium text-muted-foreground tabular-nums">
              <Sparkles className="h-3 w-3 text-primary" aria-hidden="true" />
              <span>前文脈絡記憶（{history.length} 題）</span>
            </span>
            {!followUpMode && (
              <span className="rounded bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-secondary-foreground">
                目前已切換為「獨立新題」，送出時不會帶入下列前文
              </span>
            )}
          </div>

          <div className="flex flex-wrap gap-1.5">
            {history.map((item, idx) => (
              <div
                key={`${idx}-${item}`}
                className="inline-flex min-h-[28px] max-w-full items-center gap-1 rounded-full border border-border bg-card pl-2.5 pr-1 text-xs text-foreground"
              >
                <span className="font-mono text-[10px] text-primary tabular-nums">
                  #{idx + 1}
                </span>
                <span className="max-w-[220px] truncate" title={item}>
                  {item}
                </span>
                <button
                  type="button"
                  disabled={isAsking}
                  onClick={() => onRemoveHistoryItem(idx)}
                  aria-label={`移除第 ${idx + 1} 筆前文脈絡：${item}`}
                  className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 主輸入框與送出按鈕 */}
      <PromptInput
        value={value}
        onChange={onChange}
        onSubmit={onSubmit}
        disabled={disabled || isAsking}
        placeholder={
          followUpMode && hasHistory
            ? "輸入接續追問（會參考上方前文脈絡）…"
            : "輸入規章、公告或料號問題（Enter 送出，Shift+Enter 換行）…"
        }
        footer={
          <button
            type="button"
            disabled={!canSend}
            onClick={onSubmit}
            aria-label={isAsking ? "系統正在檢索與核對中" : "送出提問"}
            className={cn(
              "inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3.5 text-xs font-semibold transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
              canSend
                ? "bg-primary text-primary-foreground hover:bg-primary/90"
                : "bg-muted text-muted-foreground cursor-not-allowed",
            )}
          >
            {isAsking ? (
              <>
                <Loader2
                  className="h-3.5 w-3.5 motion-safe:animate-spin"
                  aria-hidden="true"
                />
                <span>查證中…</span>
              </>
            ) : (
              <>
                <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                <span>送出提問</span>
              </>
            )}
          </button>
        }
      />
    </section>
  );
}
