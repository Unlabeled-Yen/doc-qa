/**
 * PromptInput — 移植自 21st Prompt Kit `@ibelick/components/prompt-input`（原作者：Julien Thibeaut / ibelick）
 * 來源網址：https://21st.collectui.pro/@ibelick/components/prompt-input
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 對接 `@/types/api` 的 `PromptInputProps` 受控輸入介面
 * - 實作隨內容自動長高之 `<textarea>`（上限 220px）、字數計數（`tabular-nums`）與底部 `footer` 工具插槽
 * - 實作中文 IME 組字保護：`!e.nativeEvent.isComposing && e.nativeEvent.keyCode !== 229` 時 `Enter` 送出、`Shift+Enter` 換行
 */

import * as React from "react";
import { cn } from "@/lib/utils";
import type { PromptInputProps } from "@/types/api";

const MAX_TEXTAREA_HEIGHT = 220;

export function PromptInput({
  value,
  onChange,
  onSubmit,
  disabled = false,
  placeholder = "請輸入規章或文件問題（Enter 送出，Shift+Enter 換行）",
  maxLength = 1000,
  footer,
}: PromptInputProps) {
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);

  React.useLayoutEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const nextHeight = Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT);
    el.style.height = `${Math.max(44, nextHeight)}px`;
    el.style.overflowY = el.scrollHeight > MAX_TEXTAREA_HEIGHT ? "auto" : "hidden";
  }, [value]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      // IME 組字期間（如中文注音／倉頡選字）禁止誤觸送出
      if (e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229) {
        return;
      }
      e.preventDefault();
      if (!disabled && value.trim()) {
        onSubmit();
      }
    }
  };

  const nearLimit = maxLength > 0 && value.length >= Math.floor(maxLength * 0.9);

  return (
    <div
      className={cn(
        "rounded-xl border border-input bg-card transition-colors",
        "focus-within:border-primary focus-within:ring-2 focus-within:ring-ring/25",
        disabled && "opacity-70",
      )}
    >
      <div className="px-3 pt-2.5 pb-1">
        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          maxLength={maxLength}
          rows={1}
          placeholder={placeholder}
          aria-label="提問輸入框"
          className={cn(
            "min-h-[44px] w-full resize-none border-0 bg-transparent p-0 text-[15px] leading-relaxed text-foreground placeholder:text-muted-foreground",
            "focus:outline-none focus-visible:outline-none",
            "disabled:cursor-not-allowed",
          )}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 px-3 py-2">
        <div className="flex items-center gap-2 text-[11px] text-muted-foreground tabular-nums">
          <span className={cn(nearLimit && "font-medium text-amber-700 dark:text-amber-300")}>
            {value.length} / {maxLength}
          </span>
          <span className="hidden sm:inline text-border">|</span>
          <span className="hidden sm:inline">Enter 送出・Shift+Enter 換行</span>
        </div>

        {footer && <div className="flex items-center gap-2">{footer}</div>}
      </div>
    </div>
  );
}
