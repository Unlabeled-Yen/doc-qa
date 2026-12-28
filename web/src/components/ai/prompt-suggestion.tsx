/**
 * PromptSuggestion — 移植自 21st Prompt Kit `@ibelick/components/prompt-suggestion`（原作者：Julien Thibeaut / ibelick）
 * 來源網址：https://21st.collectui.pro/@ibelick/components/prompt-suggestion
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 對接 `@/types/api` 的 `PromptSuggestionProps`、`StarterQuestion` 與四態語意色標
 * - `variant="gallery"`：渲染 2×2 四情境破冰範例大卡，點擊觸發 `onSelect(q, true)`（以獨立新題送出）
 * - `variant="pills"`：渲染回答後追問建議膠囊列，點擊觸發 `onSelect(q, false)`（接續追問）
 * - 移除外部資源，所有按鈕高度 >= 28px 且具備 `:focus-visible` 外框，僅使用 Lucide SVG 圖示
 */

import * as React from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CornerDownRight,
  GitCompare,
  MinusCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { EpistemicStatus, PromptSuggestionProps } from "@/types/api";

const STATUS_STYLE: Record<
  EpistemicStatus,
  { badgeClass: string; borderHover: string; icon: React.ReactNode }
> = {
  grounded: {
    badgeClass:
      "bg-[#dcefe3] text-[#175232] border-[#b7dfc6] dark:bg-emerald-950/70 dark:text-emerald-200 dark:border-emerald-800",
    borderHover: "hover:border-emerald-500/50",
    icon: <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  },
  version: {
    badgeClass:
      "bg-[#dde8f7] text-[#1c447c] border-[#bdd2ee] dark:bg-sky-950/70 dark:text-sky-200 dark:border-sky-800",
    borderHover: "hover:border-sky-500/50",
    icon: <GitCompare className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  },
  conflict: {
    badgeClass:
      "bg-[#fbe4d5] text-[#823909] border-[#f2c8ad] dark:bg-amber-950/70 dark:text-amber-200 dark:border-amber-800",
    borderHover: "hover:border-amber-500/50",
    icon: <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  },
  insufficient: {
    badgeClass:
      "bg-[#e4e7e6] text-[#3b4745] border-[#cbd2d0] dark:bg-zinc-800 dark:text-zinc-200 dark:border-zinc-700",
    borderHover: "hover:border-zinc-500/50",
    icon: <MinusCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  },
};

function stripLeadingSymbol(badge: string): string {
  return badge.replace(/^[✓↻⇄－\-]\s*/, "").trim();
}

export function PromptSuggestion({
  starters = [],
  followUps = [],
  onSelect,
  disabled = false,
  variant = "gallery",
}: PromptSuggestionProps) {
  if (variant === "pills") {
    if (followUps.length === 0) return null;

    return (
      <div className="space-y-2" role="region" aria-label="建議追問問題">
        <div className="text-xs font-medium text-muted-foreground">
          建議接續追問
        </div>
        <div className="flex flex-wrap gap-2">
          {followUps.map((question, idx) => (
            <button
              key={`${idx}-${question}`}
              type="button"
              disabled={disabled}
              onClick={() => onSelect(question, false)}
              aria-label={`接續追問：${question}`}
              className={cn(
                "inline-flex min-h-[32px] max-w-full items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1.5 text-left text-xs font-medium text-foreground shadow-xs transition-colors",
                "hover:border-primary/50 hover:bg-secondary/70",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
                "disabled:cursor-not-allowed disabled:opacity-50",
              )}
            >
              <CornerDownRight
                className="h-3.5 w-3.5 shrink-0 text-primary"
                aria-hidden="true"
              />
              <span className="line-clamp-1">{question}</span>
            </button>
          ))}
        </div>
      </div>
    );
  }

  if (starters.length === 0) return null;

  return (
    <div
      className="grid grid-cols-1 gap-3 md:grid-cols-2"
      role="region"
      aria-label="四情境範例提問卡片"
    >
      {starters.map((item, idx) => {
        const meta = STATUS_STYLE[item.category] ?? STATUS_STYLE.grounded;
        const cleanBadge = stripLeadingSymbol(item.badge);

        return (
          <button
            key={`${item.category}-${idx}`}
            type="button"
            disabled={disabled}
            onClick={() => onSelect(item.question, true)}
            aria-label={`${cleanBadge}：${item.question}`}
            className={cn(
              "group flex min-h-[112px] flex-col justify-between rounded-xl border border-border bg-card p-3.5 text-left shadow-xs transition-all",
              meta.borderHover,
              "hover:bg-accent/35 hover:shadow-sm",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold",
                    meta.badgeClass,
                  )}
                >
                  {meta.icon}
                  <span>{cleanBadge}</span>
                </span>
                <ArrowRight
                  className="h-3.5 w-3.5 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
                  aria-hidden="true"
                />
              </div>

              <div className="text-sm font-semibold leading-snug text-foreground">
                {item.question}
              </div>
            </div>

            {item.hint && (
              <p className="mt-2.5 text-xs leading-relaxed text-muted-foreground">
                {item.hint}
              </p>
            )}
          </button>
        );
      })}
    </div>
  );
}
