import { useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  Cpu,
  FolderKanban,
  Moon,
  PanelLeft,
  PanelRight,
  Quote,
  RefreshCw,
  Sun,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { ComposerBar } from "@/components/ai/composer-bar";
import { AnswerView } from "@/components/answer/answer-view";
import { KbPanel } from "@/components/kb/kb-panel";
import { RightRail } from "@/components/sources/right-rail";
import { ResizableWorkspace } from "@/components/ui/resizable";
import { SidebarShell } from "@/components/ui/sidebar-shell";
import { useDocQa } from "@/hooks/useDocQa";

export default function App() {
  const qa = useDocQa();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [healthBannerDismissed, setHealthBannerDismissed] = useState(false);

  const handleTriggerUpload = () => {
    qa.setLeftCollapsed(false);
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      qa.setLeftDrawerOpen(true);
    }
    window.setTimeout(() => {
      fileInputRef.current?.click();
    }, 50);
  };

  const kbPanelNode = (
    <KbPanel
      documents={qa.documents}
      filteredDocuments={qa.filteredDocuments}
      statusCounts={qa.statusCounts}
      isLoadingDocs={qa.isLoadingDocs}
      docsError={qa.docsError}
      keyword={qa.kbKeyword}
      onKeywordChange={qa.setKbKeyword}
      statusFilter={qa.kbStatusFilter}
      onStatusFilterChange={qa.setKbStatusFilter}
      extFilter={qa.kbExtFilter}
      onExtFilterChange={qa.setKbExtFilter}
      sortMode={qa.kbSortMode}
      onSortModeChange={qa.setKbSortMode}
      focusDocIds={qa.kbFocusDocIds}
      onClearFocusDocs={() => qa.setKbFocusDocIds(null)}
      onClearAllFilters={qa.clearAllKbFilters}
      fileInputRef={fileInputRef}
      uploadProgress={qa.uploadProgress}
      recentUploads={qa.recentUploads}
      onUploadFiles={qa.uploadFiles}
      onDismissRecentUpload={qa.dismissRecentUpload}
      onClearRecentUploads={qa.clearRecentUploads}
      onUpdateMeta={qa.updateDocumentMeta}
      onDeleteDoc={qa.deleteDocument}
      activeViewerDocId={qa.docViewerDoc?.id ?? null}
      onOpenDocViewer={(docId) => void qa.openDocViewer(docId)}
    />
  );

  const rightRailNode = (
    <RightRail
      activeTab={qa.rightTab}
      onTabChange={qa.setRightTab}
      sources={qa.activeResult?.sources ?? []}
      activeSourceN={qa.activeSourceN}
      onSelectSource={qa.selectSource}
      docViewerDoc={qa.docViewerDoc}
      docViewerLoading={qa.docViewerLoading}
      docViewerError={qa.docViewerError}
      docViewerTargetPage={qa.docViewerTargetPage}
      docViewerHighlight={qa.docViewerHighlight}
      onOpenDocViewer={(docId, page, highlight) =>
        void qa.openDocViewer(docId, page, highlight)
      }
    />
  );

  const centerPanelNode = (
    <div className="flex h-full flex-col overflow-hidden bg-background">
      <AnswerView
        info={qa.info}
        docCount={qa.documents.length}
        sessions={qa.sessions}
        activeSessionId={qa.activeSessionId}
        onSelectSession={qa.setActiveSessionId}
        activeResult={qa.activeResult}
        isAsking={qa.isAsking}
        askingQuestion={qa.askingQuestion}
        currentStage={qa.currentStage}
        stageMessage={qa.stageMessage}
        elapsedSeconds={qa.elapsedSeconds}
        askError={qa.askError}
        activeSourceN={qa.activeSourceN}
        onSelectSource={qa.selectSource}
        onOpenDocViewer={(docId, page, highlight) =>
          void qa.openDocViewer(docId, page, highlight)
        }
        onOpenDocByFilename={(filename, page) =>
          qa.openDocViewerByFilename(filename, page)
        }
        onSelectQuestion={(question, asNewTopic) =>
          void qa.askQuestion(question, { asNewTopic })
        }
        onTriggerUpload={handleTriggerUpload}
        onFocusConflictDocs={qa.focusConflictDocs}
        onOpenRightDrawer={() => qa.setRightDrawerOpen(true)}
      />

      <div className="shrink-0 border-t border-border bg-card/95 backdrop-blur">
        <ComposerBar
          value={qa.questionInput}
          onChange={qa.setQuestionInput}
          onSubmit={() => void qa.askQuestion(qa.questionInput)}
          onResetConversation={qa.resetConversation}
          onTriggerUpload={handleTriggerUpload}
          history={qa.history}
          onRemoveHistoryItem={qa.removeHistoryItem}
          followUpMode={qa.followUpMode}
          onFollowUpModeChange={qa.setFollowUpMode}
          isAsking={qa.isAsking}
          disabled={qa.documents.length === 0}
        />
      </div>
    </div>
  );

  const docCountDisplay = qa.info?.doc_count ?? qa.statusCounts.all;
  const wikiCountDisplay = qa.info?.wiki_count ?? qa.statusCounts.wiki;
  const chunkCountDisplay = qa.info?.active_chunk_count;
  const healthOk = qa.health?.ok ?? true;
  const currentModel = qa.info?.model ?? qa.health?.llm_model ?? "";
  const modelOptions =
    currentModel && !qa.models.some((m) => m.name === currentModel)
      ? [
          { name: currentModel, size_gb: 0, is_embed: false, active: true },
          ...qa.models,
        ]
      : qa.models;

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-background text-foreground">
      {/* Top Navigation Bar */}
      <header className="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-border bg-card px-3">
        <div className="flex min-w-0 items-center gap-2">
          {/* Desktop collapse left / Mobile open left drawer */}
          <button
            type="button"
            onClick={() => qa.setLeftCollapsed((v) => !v)}
            aria-label={qa.leftCollapsed ? "展開左欄文件庫" : "收合左欄文件庫"}
            title={qa.leftCollapsed ? "展開左欄文件庫" : "收合左欄文件庫"}
            className="hidden lg:inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-background text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <PanelLeft className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => qa.setLeftDrawerOpen(true)}
            aria-label="開啟知識庫文件抽屜"
            className="inline-flex lg:hidden min-h-[32px] items-center gap-1 rounded-md border border-border bg-background px-2 text-xs font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <FolderKanban className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
            <span>文件</span>
          </button>

          <div className="flex min-w-0 items-center gap-2">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
            </span>
            <h1 className="truncate text-sm font-semibold tracking-tight text-foreground">
              智慧文件問答與知識檢索系統
            </h1>
            <span className="hidden sm:inline-flex shrink-0 items-center gap-1 rounded-full border border-border bg-secondary px-2.5 py-0.5 text-[11px] font-medium text-secondary-foreground tabular-nums">
              <span>{qa.info?.name ?? "知識庫"}</span>
              <span>・</span>
              <span>{docCountDisplay} 份原件</span>
              {wikiCountDisplay > 0 && (
                <>
                  <span>＋</span>
                  <span>{wikiCountDisplay} 篇 Wiki</span>
                </>
              )}
              {typeof chunkCountDisplay === "number" && (
                <>
                  <span>・</span>
                  <span>{chunkCountDisplay} 段</span>
                </>
              )}
            </span>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          {/* Local Model Switcher */}
          {modelOptions.length > 0 && (
            <label
              className={cn(
                "inline-flex min-h-[32px] items-center gap-1.5 rounded-md border border-border bg-background px-2 py-0.5 text-xs font-medium text-foreground",
                (qa.isAsking || qa.isSwitchingModel) && "opacity-60"
              )}
              title={
                qa.modelError ??
                (qa.isSwitchingModel
                  ? "正在卸載舊模型並切換推理模型…"
                  : "切換本機推理模型（切換時自動卸載前一個模型釋放記憶體）")
              }
            >
              <Cpu
                className={cn(
                  "h-3.5 w-3.5 shrink-0 text-primary",
                  qa.isSwitchingModel && "animate-pulse"
                )}
                aria-hidden="true"
              />
              <span className="sr-only">本機推理模型</span>
              <select
                aria-label="切換本機推理模型"
                value={currentModel}
                disabled={qa.isAsking || qa.isSwitchingModel}
                onChange={(e) => {
                  const next = e.target.value;
                  if (next && next !== currentModel) {
                    void qa.switchModel(next);
                  }
                }}
                className="max-w-[165px] cursor-pointer bg-transparent text-xs font-medium text-foreground focus-visible:outline-none disabled:cursor-not-allowed"
              >
                {modelOptions.map((m) => (
                  <option
                    key={m.name}
                    value={m.name}
                    className="bg-card text-foreground"
                  >
                    {m.size_gb > 0
                      ? `${m.name} (${m.size_gb.toFixed(1)} GB)`
                      : m.name}
                  </option>
                ))}
              </select>
              {qa.isSwitchingModel && (
                <span className="hidden sm:inline text-[11px] text-muted-foreground">
                  切換中
                </span>
              )}
            </label>
          )}

          {/* Ollama Offline Health Indicator + Manual Refresh */}
          <div
            className={cn(
              "inline-flex min-h-[32px] items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
              qa.health === null
                ? "border-border bg-muted text-muted-foreground"
                : healthOk
                  ? "border-emerald-600/25 bg-emerald-50 text-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200"
                  : "border-orange-500/40 bg-orange-50 text-orange-900 dark:bg-orange-950/50 dark:text-orange-200"
            )}
            title={qa.health?.message ?? "本機模型連線狀態"}
          >
            {qa.health === null ? (
              <span className="h-2 w-2 rounded-full bg-muted-foreground animate-pulse" />
            ) : healthOk ? (
              <CheckCircle2
                className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400"
                aria-hidden="true"
              />
            ) : (
              <AlertTriangle
                className="h-3.5 w-3.5 text-orange-600 dark:text-orange-400"
                aria-hidden="true"
              />
            )}
            <span className="hidden md:inline">
              {qa.health === null
                ? "檢測中…"
                : healthOk
                  ? `本機離線就緒（${qa.health.llm_model}）`
                  : "模型服務異常"}
            </span>
            <button
              type="button"
              onClick={() => {
                setHealthBannerDismissed(false);
                void qa.refreshHealth();
              }}
              disabled={qa.isCheckingHealth}
              aria-label="重新檢測本機模型連線狀態"
              title="重新檢測"
              className="inline-flex h-6 w-6 items-center justify-center rounded-full hover:bg-background/60 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <RefreshCw
                className={cn(
                  "h-3 w-3",
                  qa.isCheckingHealth && "animate-spin"
                )}
                aria-hidden="true"
              />
            </button>
          </div>

          {/* Theme toggle */}
          <button
            type="button"
            onClick={qa.toggleTheme}
            aria-label={qa.theme === "dark" ? "切換至淺色模式" : "切換至深色模式"}
            title={qa.theme === "dark" ? "切換至淺色模式" : "切換至深色模式"}
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-background text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {qa.theme === "dark" ? (
              <Sun className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Moon className="h-4 w-4" aria-hidden="true" />
            )}
          </button>

          {/* Desktop collapse right / Mobile open right drawer */}
          <button
            type="button"
            onClick={() => qa.setRightCollapsed((v) => !v)}
            aria-label={qa.rightCollapsed ? "展開右欄來源查證" : "收合右欄來源查證"}
            title={qa.rightCollapsed ? "展開右欄來源查證" : "收合右欄來源查證"}
            className="hidden lg:inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-background text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <PanelRight className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => qa.setRightDrawerOpen(true)}
            aria-label="開啟來源與全文抽屜"
            className="inline-flex lg:hidden min-h-[32px] items-center gap-1 rounded-md border border-border bg-background px-2 text-xs font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Quote className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
            <span>來源</span>
          </button>
        </div>
      </header>

      {/* Model Switch Error Banner */}
      {qa.modelError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-2 border-b border-destructive/30 bg-destructive/10 px-3 py-1.5 text-xs text-destructive"
        >
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{qa.modelError}</span>
          </div>
          <button
            type="button"
            onClick={() => qa.setModelError(null)}
            aria-label="關閉模型切換錯誤提示"
            className="inline-flex h-6 w-6 items-center justify-center rounded hover:bg-background/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      )}

      {/* Non-blocking Health Alert Banner when Ollama / Models are not ready */}
      {qa.health && !qa.health.ok && !healthBannerDismissed && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 border-b border-orange-300/70 bg-orange-50 px-3 py-2 text-xs text-orange-950 dark:border-orange-900/60 dark:bg-orange-950/40 dark:text-orange-100"
        >
          <div className="flex flex-wrap items-center gap-2">
            <AlertTriangle
              className="h-4 w-4 shrink-0 text-orange-600 dark:text-orange-400"
              aria-hidden="true"
            />
            <span className="font-semibold">{qa.health.message}</span>
            <span className="text-orange-800 dark:text-orange-200">
              修復指令：
              <code className="mx-1 rounded bg-background/80 px-1.5 py-0.5 font-mono text-[11px]">
                ollama serve
              </code>
              與
              <code className="mx-1 rounded bg-background/80 px-1.5 py-0.5 font-mono text-[11px]">
                ollama pull {qa.health.embed_model || "bge-m3"}{" "}
                {qa.health.llm_model || "qwen3.5:4b"}
              </code>
              （左欄文件瀏覽與右欄全文閱讀仍可正常使用）
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => void qa.refreshHealth()}
              disabled={qa.isCheckingHealth}
              className="inline-flex min-h-[28px] items-center gap-1 rounded border border-orange-400/60 bg-card px-2 py-0.5 text-[11px] font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <RefreshCw
                className={cn(
                  "h-3 w-3",
                  qa.isCheckingHealth && "animate-spin"
                )}
                aria-hidden="true"
              />
              重新檢測
            </button>
            <button
              type="button"
              onClick={() => setHealthBannerDismissed(true)}
              aria-label="關閉健康警告橫幅"
              className="inline-flex h-7 w-7 items-center justify-center rounded hover:bg-background/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      {/* Main Three-Column Workspace + Responsive Drawers */}
      <main className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <SidebarShell
          leftOpen={qa.leftDrawerOpen}
          onLeftOpenChange={qa.setLeftDrawerOpen}
          rightOpen={qa.rightDrawerOpen}
          onRightOpenChange={qa.setRightDrawerOpen}
          leftTitle="知識庫文件治理"
          rightTitle={
            qa.rightTab === "document" ? "文件全文檢視" : "本次引用依據"
          }
          leftDrawerContent={kbPanelNode}
          rightDrawerContent={rightRailNode}
        >
          <ResizableWorkspace
            leftCollapsed={qa.leftCollapsed}
            rightCollapsed={qa.rightCollapsed}
            leftPanel={kbPanelNode}
            centerPanel={centerPanelNode}
            rightPanel={rightRailNode}
          />
        </SidebarShell>
      </main>
    </div>
  );
}
