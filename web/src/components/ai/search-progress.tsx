/**
 * SearchProgress — 移植自 21st Agent Elements `@21st/components/search-tool`（原作者：21st）
 * 來源網址：https://21st.collectui.pro/@21st/components/search-tool
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 改為純 Tailwind 動畫與 `motion-safe:` 前綴（移除原版動態寫入 `document.head` 的 `<style>` 標籤），完整支援 `prefers-reduced-motion`
 * - 擴充為規格書四階段步進：`search`（找資料）→ `version`（比對版本與矛盾）→ `write`（依段落作答）→ `check`（核對引用與數字）
 * - 顯示已完成打勾、執行中脈動動畫、讀秒計時器（`tabular-nums`）及「本機模型核對通過後才顯示結論」信任說明
 */

import * as React from "react";
import {
  CheckCircle2,
  Circle,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import { IconSearch } from "@tabler/icons-react";
import { cn } from "@/lib/utils";
import type { AskStage, SearchProgressProps } from "@/types/api";

const STAGES: { key: AskStage; label: string; desc: string }[] = [
  { key: "search", label: "找資料", desc: "向量與關鍵字 RRF 混合檢索" },
  { key: "version", label: "比對版本與矛盾", desc: "檢查生效日、撤回與數值衝突" },
  { key: "write", label: "依段落作答", desc: "本機模型依有效原文撰寫結論" },
  { key: "check", label: "核對引用與數字", desc: "程式逐句驗證引用與數據" },
];

export function SearchProgress({
  currentStage,
  stageMessage,
  elapsedSeconds,
  docCount,
  chunkCount,
}: SearchProgressProps) {
  const activeIndex = currentStage
    ? STAGES.findIndex((s) => s.key === currentStage)
    : -1;

  return (
    <section
      aria-live="polite"
      aria-label="檢索與查核進度"
      className="rounded-xl border border-border bg-card p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-primary/12 text-primary">
            <IconSearch className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <div className="text-sm font-semibold text-foreground">
              正在執行四階段檢索與規則查核
            </div>
            <div className="text-xs text-muted-foreground tabular-nums">
              {stageMessage || "準備查詢知識庫…"}
              {typeof docCount === "number" && typeof chunkCount === "number"
                ? `（範圍：${docCount} 份文件 / ${chunkCount} 個段落）`
                : ""}
            </div>
          </div>
        </div>

        <div className="inline-flex items-center gap-1.5 rounded-full border border-border bg-muted/60 px-2.5 py-1 text-xs font-medium text-foreground tabular-nums">
          <Loader2
            className="h-3.5 w-3.5 text-primary motion-safe:animate-spin"
            aria-hidden="true"
          />
          <span>{elapsedSeconds.toFixed(1)}s</span>
        </div>
      </div>

      <ol className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {STAGES.map((stage, idx) => {
          const isDone = activeIndex > idx;
          const isActive = activeIndex === idx || (activeIndex === -1 && idx === 0);

          return (
            <li
              key={stage.key}
              className={cn(
                "flex items-start gap-2.5 rounded-lg border p-2.5 transition-colors",
                isDone &&
                  "border-emerald-300/80 bg-[#dcefe3]/45 dark:border-emerald-800 dark:bg-emerald-950/35",
                isActive &&
                  "border-primary/60 bg-primary/8 ring-1 ring-primary/20 motion-safe:animate-pulse",
                !isDone && !isActive && "border-border bg-muted/25 opacity-70",
              )}
            >
              <span className="mt-0.5 shrink-0">
                {isDone ? (
                  <CheckCircle2
                    className="h-4 w-4 text-emerald-700 dark:text-emerald-300"
                    aria-hidden="true"
                  />
                ) : isActive ? (
                  <Loader2
                    className="h-4 w-4 text-primary motion-safe:animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <Circle
                    className="h-4 w-4 text-muted-foreground"
                    aria-hidden="true"
                  />
                )}
              </span>

              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-foreground tabular-nums">
                  {idx + 1}. {stage.label}
                </div>
                <div className="mt-0.5 text-[11px] leading-snug text-muted-foreground">
                  {stage.desc}
                </div>
              </div>
            </li>
          );
        })}
      </ol>

      <div className="mt-3 flex items-center gap-1.5 rounded-md bg-muted/50 px-2.5 py-1.5 text-[11px] text-muted-foreground">
        <ShieldCheck
          className="h-3.5 w-3.5 shrink-0 text-primary"
          aria-hidden="true"
        />
        <span>本機模型核對通過後才顯示結論，所有數值與條文皆會逐句驗證來源編號。</span>
      </div>
    </section>
  );
}
