// 三欄版面狀態：桌面版的左右欄收合、窄螢幕的左右抽屜，以及右欄目前的分頁。
import { useCallback, useState } from "react";

export type RightTab = "citations" | "document";

/** 小於此寬度（px）時側欄改用抽屜呈現，需與 ResizableWorkspace 一致 */
export const NARROW_VIEWPORT_MAX = 1024;

export function isNarrowViewport(): boolean {
  return typeof window !== "undefined" && window.innerWidth < NARROW_VIEWPORT_MAX;
}

export function useLayout() {
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState(false);
  const [leftDrawerOpen, setLeftDrawerOpen] = useState(false);
  const [rightDrawerOpen, setRightDrawerOpen] = useState(false);
  const [rightTab, setRightTab] = useState<RightTab>("citations");

  /** 確保左欄可見：桌面版展開，窄螢幕打開抽屜 */
  const revealLeftRail = useCallback(() => {
    setLeftCollapsed(false);
    if (isNarrowViewport()) setLeftDrawerOpen(true);
  }, []);

  /** 切換右欄分頁並確保右欄可見 */
  const revealRightRail = useCallback((tab: RightTab) => {
    setRightTab(tab);
    setRightCollapsed(false);
    if (isNarrowViewport()) setRightDrawerOpen(true);
  }, []);

  return {
    leftCollapsed,
    setLeftCollapsed,
    rightCollapsed,
    setRightCollapsed,
    leftDrawerOpen,
    setLeftDrawerOpen,
    rightDrawerOpen,
    setRightDrawerOpen,
    rightTab,
    setRightTab,
    revealLeftRail,
    revealRightRail,
  };
}
