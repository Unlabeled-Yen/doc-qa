// 頁面層級的狀態組合：把主題、版面、模型狀態、文件庫、全文檢視與問答串流等
// 各自獨立的 hook 串在一起，對 App.tsx 提供單一物件介面。
import { useCallback, useEffect, useRef } from "react";
import { useAskStream } from "./useAskStream";
import { useDocViewer } from "./useDocViewer";
import { useKbDocuments } from "./useKbDocuments";
import { useLayout } from "./useLayout";
import { useModels } from "./useModels";
import { useTheme } from "./useTheme";

// 讓既有元件可以繼續從 "@/hooks/useDocQa" 匯入型別與工具
export type { KbExtFilter, KbSortMode, KbStatusFilter } from "@/lib/kb-filters";
export { getDocExtension } from "@/lib/documents";
export type { RightTab } from "./useLayout";
export type { ThemeMode } from "./useTheme";
export type { QaSessionEntry } from "./useAskStream";
export type { UploadProgressState } from "./useKbDocuments";

export function useDocQa() {
  const { theme, toggleTheme } = useTheme();
  const layout = useLayout();
  const { setRightTab, revealLeftRail, revealRightRail } = layout;

  const ask = useAskStream({ onAskStart: () => setRightTab("citations") });
  const modelState = useModels({ isAsking: ask.isAsking });

  const viewer = useDocViewer({
    onOpen: () => revealRightRail("document"),
    onClose: () => setRightTab("citations"),
  });

  const kb = useKbDocuments({
    onLibraryChanged: modelState.refreshInfo,
    onDocumentUpdated: viewer.reloadIfShowing,
    onDocumentDeleted: viewer.closeIfShowing,
  });

  // 初次載入：四個端點各打一次。所有 refresh 函式都是穩定參照，
  // 再以 ref 防止 React StrictMode 開發模式下重複觸發。
  const { refreshInfo, refreshHealth, refreshModels } = modelState;
  const { refreshDocuments, documents, focusDocuments } = kb;
  const didInitialLoadRef = useRef(false);
  useEffect(() => {
    if (didInitialLoadRef.current) return;
    didInitialLoadRef.current = true;
    void refreshInfo();
    void refreshHealth();
    void refreshModels();
    void refreshDocuments();
  }, [refreshInfo, refreshHealth, refreshModels, refreshDocuments]);

  const { openDocViewer } = viewer;
  const openDocViewerByFilename = useCallback(
    (filename: string, targetPage?: number | null) => {
      const target = documents.find((d) => d.filename === filename);
      if (target) void openDocViewer(target.id, targetPage);
    },
    [documents, openDocViewer]
  );

  // 回答中的引用編號與右欄來源清單雙向同步
  const { setActiveSourceN, resetConversation: resetAsk } = ask;
  const selectSource = useCallback(
    (n: number) => {
      setActiveSourceN(n);
      revealRightRail("citations");
    },
    [setActiveSourceN, revealRightRail]
  );

  const resetConversation = useCallback(() => {
    resetAsk();
    setRightTab("citations");
  }, [resetAsk, setRightTab]);

  // 在左欄只顯示發生矛盾的文件，方便檢查或補填日期
  const focusConflictDocs = useCallback(
    (docIds: number[]) => {
      if (focusDocuments(docIds)) revealLeftRail();
    },
    [focusDocuments, revealLeftRail]
  );

  return {
    // 主題
    theme,
    toggleTheme,

    // 版面與抽屜
    leftCollapsed: layout.leftCollapsed,
    setLeftCollapsed: layout.setLeftCollapsed,
    rightCollapsed: layout.rightCollapsed,
    setRightCollapsed: layout.setRightCollapsed,
    leftDrawerOpen: layout.leftDrawerOpen,
    setLeftDrawerOpen: layout.setLeftDrawerOpen,
    rightDrawerOpen: layout.rightDrawerOpen,
    setRightDrawerOpen: layout.setRightDrawerOpen,
    rightTab: layout.rightTab,
    setRightTab,

    // 知識庫資訊、模型與健康狀態
    info: modelState.info,
    health: modelState.health,
    provider: modelState.provider,
    backendReachable: modelState.backendReachable,
    isCheckingHealth: modelState.isCheckingHealth,
    refreshHealth,
    models: modelState.models,
    isSwitchingModel: modelState.isSwitchingModel,
    modelError: modelState.modelError,
    setModelError: modelState.setModelError,
    refreshModels,
    switchModel: modelState.switchModel,
    serviceNotice: modelState.serviceNotice,
    dismissServiceNotice: modelState.dismissServiceNotice,

    // 文件清單與篩選
    documents,
    filteredDocuments: kb.filteredDocuments,
    statusCounts: kb.statusCounts,
    isLoadingDocs: kb.isLoadingDocs,
    docsError: kb.docsError,
    refreshDocuments,
    kbKeyword: kb.kbKeyword,
    setKbKeyword: kb.setKbKeyword,
    kbStatusFilter: kb.kbStatusFilter,
    setKbStatusFilter: kb.setKbStatusFilter,
    kbExtFilter: kb.kbExtFilter,
    setKbExtFilter: kb.setKbExtFilter,
    kbSortMode: kb.kbSortMode,
    setKbSortMode: kb.setKbSortMode,
    kbFocusDocIds: kb.kbFocusDocIds,
    setKbFocusDocIds: kb.setKbFocusDocIds,
    clearAllKbFilters: kb.clearAllKbFilters,

    // 上傳與匯入確認卡
    uploadProgress: kb.uploadProgress,
    recentUploads: kb.recentUploads,
    uploadFiles: kb.uploadFiles,
    dismissRecentUpload: kb.dismissRecentUpload,
    clearRecentUploads: kb.clearRecentUploads,

    // 文件修正、刪除與全文檢視
    updateDocumentMeta: kb.updateDocumentMeta,
    deleteDocument: kb.deleteDocument,
    docViewerDoc: viewer.docViewerDoc,
    docViewerLoading: viewer.docViewerLoading,
    docViewerError: viewer.docViewerError,
    docViewerTargetPage: viewer.docViewerTargetPage,
    docViewerHighlight: viewer.docViewerHighlight,
    openDocViewer,
    openDocViewerByFilename,

    // 問答與引用
    questionInput: ask.questionInput,
    setQuestionInput: ask.setQuestionInput,
    history: ask.history,
    removeHistoryItem: ask.removeHistoryItem,
    followUpMode: ask.followUpMode,
    setFollowUpMode: ask.setFollowUpMode,
    isAsking: ask.isAsking,
    askingQuestion: ask.askingQuestion,
    currentStage: ask.currentStage,
    stageMessage: ask.stageMessage,
    elapsedSeconds: ask.elapsedSeconds,
    askError: ask.askError,
    sessions: ask.sessions,
    activeSessionId: ask.activeSessionId,
    setActiveSessionId: ask.setActiveSessionId,
    activeResult: ask.activeResult,
    askQuestion: ask.askQuestion,
    resetConversation,
    activeSourceN: ask.activeSourceN,
    selectSource,
    focusConflictDocs,
  };
}
