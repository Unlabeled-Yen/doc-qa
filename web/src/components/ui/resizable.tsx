/**
 * ResizableWorkspace — 移植自 21st `@sean0205/components/resizable`（ReUI，原作者：sean0205）
 * 來源網址：https://21st.collectui.pro/@sean0205/components/resizable
 * 授權條款：MIT License
 * 本地修改摘要：
 * - 封裝 `react-resizable-panels` 的 `PanelGroup` / `Panel` / `PanelResizeHandle`，實作左／中／右三欄工作台
 * - 支援 `leftCollapsed` 與 `rightCollapsed` 動態顯示／隱藏側欄，以及雙擊分隔線復位預設欄寬（22% / 46% / 32%）
 * - 偵測 `<1024px` 窄視窗時僅渲染 `centerPanel`，將側欄交由 `SidebarShell` 抽屜承載
 */

import * as React from "react";
import { GripVertical } from "lucide-react";
import * as ResizablePrimitive from "react-resizable-panels";
import { cn } from "@/lib/utils";
import type { ResizableWorkspaceProps } from "@/types/api";

function useIsDesktop(breakpoint = 1024): boolean {
  const [isDesktop, setIsDesktop] = React.useState<boolean>(() => {
    if (typeof window === "undefined") return true;
    return window.innerWidth >= breakpoint;
  });

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia(`(min-width: ${breakpoint}px)`);
    const update = () => setIsDesktop(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, [breakpoint]);

  return isDesktop;
}

interface WorkspaceResizeHandleProps {
  label: string;
  onResetLayout: () => void;
}

function WorkspaceResizeHandle({
  label,
  onResetLayout,
}: WorkspaceResizeHandleProps) {
  return (
    <ResizablePrimitive.PanelResizeHandle
      aria-label={label}
      title="拖曳調整欄寬，雙擊恢復預設比例"
      onDoubleClick={onResetLayout}
      className={cn(
        "group relative flex w-1.5 shrink-0 cursor-col-resize items-center justify-center bg-border/70 transition-colors",
        "hover:bg-primary/40 active:bg-primary/60",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
      )}
    >
      <div className="z-10 flex h-7 w-3.5 items-center justify-center rounded-sm border border-border bg-card text-muted-foreground shadow-sm transition-colors group-hover:border-primary/50 group-hover:text-foreground">
        <GripVertical className="h-3 w-3" aria-hidden="true" />
      </div>
    </ResizablePrimitive.PanelResizeHandle>
  );
}

export function ResizableWorkspace({
  leftCollapsed,
  rightCollapsed,
  leftPanel,
  centerPanel,
  rightPanel,
}: ResizableWorkspaceProps) {
  const isDesktop = useIsDesktop(1024);
  const groupRef = React.useRef<ResizablePrimitive.ImperativePanelGroupHandle>(null);

  const handleResetLayout = React.useCallback(() => {
    const group = groupRef.current;
    if (!group) return;
    if (!leftCollapsed && !rightCollapsed) {
      group.setLayout([22, 46, 32]);
    } else if (!leftCollapsed && rightCollapsed) {
      group.setLayout([24, 76]);
    } else if (leftCollapsed && !rightCollapsed) {
      group.setLayout([64, 36]);
    } else {
      group.setLayout([100]);
    }
  }, [leftCollapsed, rightCollapsed]);

  if (!isDesktop) {
    return (
      <div className="flex h-full min-h-0 w-full flex-1 flex-col overflow-hidden">
        {centerPanel}
      </div>
    );
  }

  return (
    <ResizablePrimitive.PanelGroup
      ref={groupRef}
      direction="horizontal"
      autoSaveId="docqa-workspace-layout-v1"
      className="flex h-full min-h-0 w-full flex-1"
    >
      {!leftCollapsed && (
        <>
          <ResizablePrimitive.Panel
            id="docqa-left-panel"
            order={1}
            defaultSize={22}
            minSize={16}
            maxSize={38}
            className="flex min-h-0 flex-col overflow-hidden bg-card"
          >
            {leftPanel}
          </ResizablePrimitive.Panel>
          <WorkspaceResizeHandle
            label="調整左側知識庫與中間問答區寬度"
            onResetLayout={handleResetLayout}
          />
        </>
      )}

      <ResizablePrimitive.Panel
        id="docqa-center-panel"
        order={2}
        defaultSize={
          !leftCollapsed && !rightCollapsed
            ? 46
            : !leftCollapsed
              ? 78
              : !rightCollapsed
                ? 68
                : 100
        }
        minSize={32}
        className="flex min-h-0 flex-col overflow-hidden bg-background"
      >
        {centerPanel}
      </ResizablePrimitive.Panel>

      {!rightCollapsed && (
        <>
          <WorkspaceResizeHandle
            label="調整中間問答區與右側來源原文欄寬度"
            onResetLayout={handleResetLayout}
          />
          <ResizablePrimitive.Panel
            id="docqa-right-panel"
            order={3}
            defaultSize={32}
            minSize={22}
            maxSize={52}
            className="flex min-h-0 flex-col overflow-hidden bg-card"
          >
            {rightPanel}
          </ResizablePrimitive.Panel>
        </>
      )}
    </ResizablePrimitive.PanelGroup>
  );
}
