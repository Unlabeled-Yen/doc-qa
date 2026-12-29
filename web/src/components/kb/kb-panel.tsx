// KbPanel：左欄文件庫面板，整合拖曳匯入、搜尋篩選、版本家族分組，以及單份文件的版本資訊修正與移除。
import { memo, useState, type RefObject } from "react";
import {
  AlertCircle,
  BookOpen,
  CalendarClock,
  ChevronDown,
  ChevronRight,
  Edit3,
  FileText,
  FolderKanban,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type {
  KbExtFilter,
  KbSortMode,
  KbStatusFilter,
  UploadProgressState,
} from "@/hooks/useDocQa";
import type { DocumentItem, MetaPatch, UploadResult } from "@/types/api";
import { FilterTokenBar } from "./filter-token-bar";
import { FilterToolbar } from "./filter-toolbar";
import { StatusChips } from "./status-chips";
import { UploadDropzone } from "./upload-dropzone";

export interface KbPanelProps {
  documents: DocumentItem[];
  filteredDocuments: DocumentItem[];
  statusCounts: Record<KbStatusFilter, number>;
  isLoadingDocs: boolean;
  docsError: string | null;
  keyword: string;
  onKeywordChange: (val: string) => void;
  statusFilter: KbStatusFilter;
  onStatusFilterChange: (next: KbStatusFilter) => void;
  extFilter: KbExtFilter;
  onExtFilterChange: (next: KbExtFilter) => void;
  sortMode: KbSortMode;
  onSortModeChange: (next: KbSortMode) => void;
  focusDocIds: number[] | null;
  onClearFocusDocs: () => void;
  onClearAllFilters: () => void;
  fileInputRef: RefObject<HTMLInputElement>;
  uploadProgress: UploadProgressState | null;
  recentUploads: UploadResult[];
  onUploadFiles: (files: FileList | File[]) => Promise<void>;
  onDismissRecentUpload: (index: number) => void;
  onClearRecentUploads: () => void;
  onUpdateMeta: (
    docId: number,
    patch: MetaPatch
  ) => Promise<{ ok: boolean; error?: string }>;
  onDeleteDoc: (docId: number) => Promise<{ ok: boolean; error?: string }>;
  activeViewerDocId: number | null;
  onOpenDocViewer: (docId: number) => void;
}

const CATEGORY_BADGE: Record<
  string,
  { label: string; className: string }
> = {
  active: {
    label: "現行",
    className:
      "bg-emerald-100 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200",
  },
  amended: {
    label: "改版／修改",
    className:
      "bg-sky-100 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200",
  },
  superseded: {
    label: "舊版",
    className:
      "bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-300",
  },
  void: {
    label: "已撤回／廢止",
    className:
      "bg-rose-100 text-rose-900 dark:bg-rose-950/60 dark:text-rose-200",
  },
  draft: {
    label: "草案",
    className:
      "bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200",
  },
  pending: {
    label: "尚未生效",
    className:
      "bg-indigo-100 text-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-200",
  },
  wiki: {
    label: "Wiki／ERP 彙整",
    className:
      "bg-violet-100 text-violet-900 dark:bg-violet-950/60 dark:text-violet-200",
  },
};

interface DocCardProps {
  doc: DocumentItem;
  isActiveViewer: boolean;
  onOpenViewer: (docId: number) => void;
  onUpdateMeta: (
    docId: number,
    patch: MetaPatch
  ) => Promise<{ ok: boolean; error?: string }>;
  onDeleteDoc: (docId: number) => Promise<{ ok: boolean; error?: string }>;
}

const DocCard = memo(function DocCard({
  doc,
  isActiveViewer,
  onOpenViewer,
  onUpdateMeta,
  onDeleteDoc,
}: DocCardProps) {
  const [editOpen, setEditOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  // 展開表單時初始化編輯欄位狀態
  const [title, setTitle] = useState(doc.title);
  const [version, setVersion] = useState(doc.version);
  const [effectiveDate, setEffectiveDate] = useState(doc.effective_date);
  const [announceDate, setAnnounceDate] = useState(doc.announce_date);
  const [status, setStatus] = useState<"" | "void" | "draft">(
    doc.status === "void" || doc.status === "draft" ? doc.status : ""
  );
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const toggleEdit = () => {
    if (!editOpen) {
      setTitle(doc.title);
      setVersion(doc.version);
      setEffectiveDate(doc.effective_date);
      setAnnounceDate(doc.announce_date);
      setStatus(
        doc.status === "void" || doc.status === "draft" ? doc.status : ""
      );
      setSaveError(null);
      setConfirmDelete(false);
    }
    setEditOpen((v) => !v);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveError(null);
    const res = await onUpdateMeta(doc.id, {
      title: title.trim() || doc.title,
      version: version.trim(),
      effective_date: effectiveDate,
      announce_date: announceDate,
      status,
    });
    setSaving(false);
    if (res.ok) {
      setEditOpen(false);
    } else {
      setSaveError(res.error ?? "儲存失敗");
    }
  };

  const handleConfirmDelete = async () => {
    setDeleting(true);
    setSaveError(null);
    const res = await onDeleteDoc(doc.id);
    setDeleting(false);
    if (!res.ok) {
      setSaveError(res.error ?? "移除文件失敗");
    }
  };

  const badge = CATEGORY_BADGE[doc.category ?? "active"] ?? CATEGORY_BADGE.active;
  const missingDate = !doc.effective_date && !doc.announce_date;

  return (
    <article
      style={{ contentVisibility: "auto", containIntrinsicSize: "96px" }}
      className={cn(
        "rounded-lg border p-2.5 transition-colors",
        isActiveViewer
          ? "border-primary bg-primary/5 ring-1 ring-primary/30"
          : "border-border bg-card hover:border-primary/40"
      )}
    >
      {/* 卡片主體：點擊開啟右欄全文檢視 */}
      <button
        type="button"
        onClick={() => onOpenViewer(doc.id)}
        className="w-full text-left rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-[13px] font-semibold leading-snug text-foreground line-clamp-2">
            {doc.title}
          </h3>
          <span
            className={cn(
              "shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold leading-none",
              badge.className
            )}
          >
            {badge.label}
          </span>
        </div>

        <div className="mt-1 flex items-center gap-1 text-[11px] text-muted-foreground">
          <FileText className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span className="truncate">{doc.filename}</span>
        </div>

        <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted-foreground tabular-nums">
          {doc.version && <span>版本 {doc.version}</span>}
          {doc.effective_date && <span>生效 {doc.effective_date}</span>}
          {!doc.effective_date && doc.announce_date && (
            <span>公告 {doc.announce_date}</span>
          )}
          {doc.doc_no && <span>字號 {doc.doc_no}</span>}
          <span>{doc.chunk_count} 段</span>
          {missingDate && (
            <span className="inline-flex items-center gap-0.5 text-amber-700 dark:text-amber-300">
              <CalendarClock className="h-3 w-3" aria-hidden="true" />
              待補日期
            </span>
          )}
        </div>

        {doc.tags.length > 0 && (
          <div className="mt-1.5 flex flex-wrap gap-1">
            {doc.tags.map((tag) => (
              <span
                key={tag}
                className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-foreground"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
      </button>

      {/* 底部操作列：閱讀全文與展開修正表單 */}
      <div className="mt-2 flex items-center justify-between border-t border-border/60 pt-1.5 text-[11px]">
        <button
          type="button"
          onClick={() => onOpenViewer(doc.id)}
          className="inline-flex min-h-[28px] items-center gap-1 rounded px-1.5 font-medium text-primary hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <BookOpen className="h-3 w-3" aria-hidden="true" />
          閱讀全文
        </button>

        {doc.id > 0 ? (
          <button
            type="button"
            onClick={toggleEdit}
            aria-expanded={editOpen}
            className="inline-flex min-h-[28px] items-center gap-1 rounded px-1.5 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {editOpen ? (
              <ChevronDown className="h-3 w-3" aria-hidden="true" />
            ) : (
              <ChevronRight className="h-3 w-3" aria-hidden="true" />
            )}
            <Edit3 className="h-3 w-3" aria-hidden="true" />
            修正版本資訊
          </button>
        ) : (
          <span className="px-1.5 text-[10px] text-muted-foreground">
            新公告自動覆蓋
          </span>
        )}
      </div>

      {/* 可收合的版本資訊修正與移除表單 */}
      {editOpen && (
        <form
          onSubmit={handleSave}
          className="mt-2 space-y-2 rounded-md border border-border bg-muted/30 p-2.5 text-xs"
        >
          <label className="block space-y-1">
            <span className="text-muted-foreground">
              標題（同名文件視為同一規範的不同版本）
            </span>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              maxLength={100}
              className="w-full rounded border border-input bg-card px-2 py-1 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label className="block space-y-1">
              <span className="text-muted-foreground">版本號</span>
              <input
                type="text"
                value={version}
                onChange={(e) => setVersion(e.target.value)}
                maxLength={20}
                className="w-full rounded border border-input bg-card px-2 py-1 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-muted-foreground">文件狀態</span>
              <select
                value={status}
                onChange={(e) =>
                  setStatus(e.target.value as "" | "void" | "draft")
                }
                className="w-full rounded border border-input bg-card px-2 py-1 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="">有效</option>
                <option value="void">已廢止或撤回</option>
                <option value="draft">草案／提案</option>
              </select>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <label className="block space-y-1">
              <span className="text-muted-foreground">生效日</span>
              <input
                type="date"
                value={effectiveDate}
                onChange={(e) => setEffectiveDate(e.target.value)}
                className="w-full rounded border border-input bg-card px-2 py-1 text-xs text-foreground tabular-nums focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-muted-foreground">公告日</span>
              <input
                type="date"
                value={announceDate}
                onChange={(e) => setAnnounceDate(e.target.value)}
                className="w-full rounded border border-input bg-card px-2 py-1 text-xs text-foreground tabular-nums focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </label>
          </div>

          {saveError && (
            <p className="font-medium text-destructive" role="alert">
              {saveError}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-1.5 pt-1">
            <button
              type="submit"
              disabled={saving}
              className="min-h-[28px] rounded bg-primary px-2.5 py-1 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {saving ? "儲存中…" : "儲存修正"}
            </button>

            {confirmDelete ? (
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={deleting}
                  onClick={handleConfirmDelete}
                  className="min-h-[28px] rounded bg-destructive px-2 py-1 text-xs font-medium text-destructive-foreground hover:opacity-90 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {deleting ? "移除中…" : "確定移除"}
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDelete(false)}
                  className="min-h-[28px] rounded border border-border bg-card px-2 py-1 text-xs text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  取消
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                className="inline-flex min-h-[28px] items-center gap-1 rounded border border-destructive/30 bg-card px-2 py-1 text-xs text-destructive hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Trash2 className="h-3 w-3" aria-hidden="true" />
                移除
              </button>
            )}
          </div>
        </form>
      )}
    </article>
  );
});

export function KbPanel({
  documents,
  filteredDocuments,
  statusCounts,
  isLoadingDocs,
  docsError,
  keyword,
  onKeywordChange,
  statusFilter,
  onStatusFilterChange,
  extFilter,
  onExtFilterChange,
  sortMode,
  onSortModeChange,
  focusDocIds,
  onClearFocusDocs,
  onClearAllFilters,
  fileInputRef,
  uploadProgress,
  recentUploads,
  onUploadFiles,
  onDismissRecentUpload,
  onClearRecentUploads,
  onUpdateMeta,
  onDeleteDoc,
  activeViewerDocId,
  onOpenDocViewer,
}: KbPanelProps) {
  // 當排序設為「依規範家族分組」時，以 family_key 聚合文件清單
  const groupedFamilies =
    sortMode === "family"
      ? filteredDocuments.reduce<Map<string, DocumentItem[]>>((acc, doc) => {
          const key = doc.family_key || doc.title;
          const list = acc.get(key) ?? [];
          list.push(doc);
          acc.set(key, list);
          return acc;
        }, new Map())
      : null;

  return (
    <div className="flex h-full flex-col overflow-hidden bg-background/40">
      {/* 面板標題、拖曳匯入區與篩選列 */}
      <div className="shrink-0 space-y-2.5 border-b border-border bg-card p-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <FolderKanban
              className="h-4 w-4 text-primary"
              aria-hidden="true"
            />
            <h2 className="text-xs font-semibold tracking-wide text-foreground">
              知識庫文件治理
            </h2>
          </div>
          <span className="tabular-nums rounded-full bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
            共 {documents.length} 份
          </span>
        </div>

        <UploadDropzone
          fileInputRef={fileInputRef}
          uploadProgress={uploadProgress}
          recentUploads={recentUploads}
          onUploadFiles={onUploadFiles}
          onDismissRecent={onDismissRecentUpload}
          onClearRecent={onClearRecentUploads}
          onUpdateMeta={onUpdateMeta}
          onDeleteDoc={onDeleteDoc}
          onOpenDocViewer={onOpenDocViewer}
        />

        {/* 關鍵字搜尋 */}
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <input
            type="text"
            value={keyword}
            onChange={(e) => onKeywordChange(e.target.value)}
            placeholder="搜尋標題、檔名、文號或標籤…"
            aria-label="搜尋知識庫文件"
            className="min-h-[32px] w-full rounded-md border border-input bg-background pl-8 pr-8 py-1 text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
          {keyword && (
            <button
              type="button"
              onClick={() => onKeywordChange("")}
              aria-label="清除搜尋關鍵字"
              className="absolute right-1.5 top-1/2 inline-flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        <StatusChips
          value={statusFilter}
          onChange={onStatusFilterChange}
          counts={statusCounts}
        />

        <FilterTokenBar
          extFilter={extFilter}
          onExtFilterChange={onExtFilterChange}
          sortMode={sortMode}
          onSortModeChange={onSortModeChange}
        />

        <FilterToolbar
          keyword={keyword}
          onClearKeyword={() => onKeywordChange("")}
          statusFilter={statusFilter}
          onClearStatus={() => onStatusFilterChange("all")}
          extFilter={extFilter}
          onClearExt={() => onExtFilterChange("all")}
          sortMode={sortMode}
          onClearSort={() => onSortModeChange("default")}
          focusDocIds={focusDocIds}
          onClearFocusDocs={onClearFocusDocs}
          onClearAll={onClearAllFilters}
          shownCount={filteredDocuments.length}
          totalCount={documents.length}
        />
      </div>

      {/* 文件卡片清單 */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {docsError && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{docsError}</span>
          </div>
        )}

        {isLoadingDocs && documents.length === 0 ? (
          <div className="space-y-2" aria-busy="true">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="h-20 animate-pulse rounded-lg border border-border bg-card/60"
              />
            ))}
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border bg-card p-6 text-center text-xs text-muted-foreground">
            {documents.length === 0
              ? "尚未匯入任何文件。可將 PDF、MD 或 TXT 拖曳至上方區域。"
              : "目前篩選條件下沒有符合的文件。"}
          </div>
        ) : groupedFamilies ? (
          <div className="space-y-4">
            {Array.from(groupedFamilies.entries()).map(([family, docs]) => (
              <div key={family} className="space-y-1.5">
                <div className="sticky top-0 z-10 flex items-center justify-between rounded bg-muted/90 px-2 py-1 text-[11px] font-semibold text-foreground backdrop-blur">
                  <span className="truncate">{family}</span>
                  <span className="tabular-nums text-muted-foreground">
                    {docs.length} 版
                  </span>
                </div>
                {docs.map((doc) => (
                  <DocCard
                    key={doc.id}
                    doc={doc}
                    isActiveViewer={activeViewerDocId === doc.id}
                    onOpenViewer={onOpenDocViewer}
                    onUpdateMeta={onUpdateMeta}
                    onDeleteDoc={onDeleteDoc}
                  />
                ))}
              </div>
            ))}
          </div>
        ) : (
          filteredDocuments.map((doc) => (
            <DocCard
              key={doc.id}
              doc={doc}
              isActiveViewer={activeViewerDocId === doc.id}
              onOpenViewer={onOpenDocViewer}
              onUpdateMeta={onUpdateMeta}
              onDeleteDoc={onDeleteDoc}
            />
          ))
        )}
      </div>
    </div>
  );
}
