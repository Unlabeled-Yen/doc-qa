/**
 * SidebarShell — 移植自 21st `@shadcn/components/sidebar`（原作者：shadcn / shadcn/ui）
 * 來源網址：https://21st.collectui.pro/@shadcn/components/sidebar
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 移除 `document.cookie` 狀態寫入與 `next/*` 依賴，改為完全受控的 `leftOpen` / `rightOpen` Props
 * - 透過 `@radix-ui/react-dialog` 實作 `<1024px` 左右雙向滑出 Sheet 抽屜（含焦點陷阱、Esc 關閉、遮罩與無障礙標題）
 * - 確保關閉按鈕高度 >= 28px 並具備清晰 `:focus-visible` 外框
 */

import * as React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import type { SidebarShellProps } from "@/types/api";

interface DrawerSheetProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  side: "left" | "right";
  title: string;
  children: React.ReactNode;
}

function DrawerSheet({
  open,
  onOpenChange,
  side,
  title,
  children,
}: DrawerSheetProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay
          className={cn(
            "fixed inset-0 z-40 bg-black/45 backdrop-blur-[1px] transition-opacity lg:hidden",
          )}
        />
        <Dialog.Content
          aria-describedby={undefined}
          className={cn(
            "fixed inset-y-0 z-50 flex w-[min(90vw,360px)] flex-col bg-card text-card-foreground shadow-xl outline-none lg:hidden",
            "transition-transform duration-200 ease-out",
            side === "left"
              ? "left-0 border-r border-border"
              : "right-0 border-l border-border",
          )}
        >
          <div className="flex items-center justify-between gap-2 border-b border-border px-3.5 py-2.5">
            <Dialog.Title className="truncate text-sm font-semibold text-foreground">
              {title}
            </Dialog.Title>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label={`關閉${title}`}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-transparent text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function SidebarShell({
  leftOpen,
  onLeftOpenChange,
  rightOpen,
  onRightOpenChange,
  leftTitle = "知識庫文件",
  rightTitle = "來源與原文查證",
  leftDrawerContent,
  rightDrawerContent,
  children,
}: SidebarShellProps) {
  return (
    <div className="relative flex h-full min-h-0 w-full flex-1 flex-col overflow-hidden">
      {children}

      <DrawerSheet
        open={leftOpen}
        onOpenChange={onLeftOpenChange}
        side="left"
        title={leftTitle}
      >
        {leftDrawerContent}
      </DrawerSheet>

      <DrawerSheet
        open={rightOpen}
        onOpenChange={onRightOpenChange}
        side="right"
        title={rightTitle}
      >
        {rightDrawerContent}
      </DrawerSheet>
    </div>
  );
}
