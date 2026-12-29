// UploadDropzone：多檔拖曳／點擊匯入區，並顯示剛匯入文件的抽取結果確認卡（可就地修正版本資訊或立即移除）。
import { useState, type DragEvent, type RefObject } from "react";
import {
  AlertCircle,
  CalendarClock,
  Check,
  Edit3,
  FilePlus2,
  Loader2,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { UploadProgressState } from "@/hooks/useDocQa";
import type { MetaPatch, UploadResult } from "@/types/api";

export interface UploadDropzoneProps {
  fileInputRef: RefObject<HTMLInputElement>;
  uploadProgress: UploadProgressState | null;
  recentUploads: UploadResult[];
  onUploadFiles: (files: FileList | File[]) => Promise<void>;
  onDismissRecent: (index: number) => void;
  onClearRecent: () => void;
  onUpdateMeta: (
    docId: number,
    patch: MetaPatch
  ) => Promise<{ ok: boolean; error?: string }>;
  onDeleteDoc: (docId: number) => Promise<{ ok: boolean; error?: string }>;
  onOpenDocViewer: (docId: number) => void;
}

interface QuickEditFormProps {
  result: UploadResult;
  onCancel: () => void;
  onSave: (
    docId: number,
    patch: MetaPatch
  ) => Promise<{ ok: boolean; error?: string }>;
}

function QuickEditForm({ result, onCancel, onSave }: QuickEditFormProps) {
  const doc = result.doc;
  const [title, setTitle] = useState(doc?.title ?? "");
  const [version, setVersion] = useState(doc?.version ?? "");
  const [effectiveDate, setEffectiveDate] = useState(doc?.effective_date ?? "");
  const [announceDate, setAnnounceDate] = useState(doc?.announce_date ?? "");
  const [status, setStatus] = useState<"" | "void" | "draft">(
    doc?.status === "void" || doc?.status === "draft" ? doc.status : ""
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!doc) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const res = await onSave(doc.id, {
      title: title.trim() || doc.title,
      version: version.trim(),
      effective_date: effectiveDate,
      announce_date: announceDate,
      status,
    });
    setSaving(false);
    if (res.ok) {
      onCancel();
    } else {
      setError(res.error ?? "儲存失敗");
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="mt-2 space-y-2 rounded-md border border-border bg-background/80 p-2.5 text-xs"
    >
      <label className="block space-y-1">
        <span className="text-muted-foreground">文件標題（同名視為同規範家族）</span>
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
            placeholder="例：v2.1"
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
      {error && (
        <p className="text-destructive font-medium" role="alert">
          {error}
        </p>
      )}
      <div className="flex items-center justify-end gap-1.5 pt-1">
        <button
          type="button"
          onClick={onCancel}
          className="min-h-[28px] rounded border border-border bg-card px-2.5 py-1 text-xs text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          取消
        </button>
        <button
          type="submit"
          disabled={saving}
          className="min-h-[28px] rounded bg-primary px-2.5 py-1 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {saving ? "儲存中…" : "儲存修正"}
        </button>
      </div>
    </form>
  );
}

export function UploadDropzone({
  fileInputRef,
  uploadProgress,
  recentUploads,
  onUploadFiles,
  onDismissRecent,
  onClearRecent,
  onUpdateMeta,
  onDeleteDoc,
  onOpenDocViewer,
}: UploadDropzoneProps) {
  const [isDragOver, setIsDragOver] = useState(false);
  const [editingDocId, setEditingDocId] = useState<number | null>(null);
  const [removingId, setRemovingId] = useState<number | null>(null);
  const [removeErrors, setRemoveErrors] = useState<Record<number, string>>({});

  const handleDragOver = (e: DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const handleDragLeave = (e: DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setIsDragOver(false);
  };

  const handleDrop = (e: DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      void onUploadFiles(e.dataTransfer.files);
    }
  };

  const addedCount = recentUploads.filter((r) => r.status === "added").length;
  const dupCount = recentUploads.filter((r) => r.status === "duplicate").length;
  const errCount = recentUploads.filter((r) => r.status === "error").length;

  const uploadLiveStatus = uploadProgress
    ? `正在匯入第 ${uploadProgress.current} / ${uploadProgress.total} 份文件：${uploadProgress.filename}`
    : "";

  return (
    <div className="space-y-2.5">
      <p className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {uploadLiveStatus}
      </p>
      {/* 多檔拖曳匯入區 */}
      <label
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border border-dashed px-3 py-3 text-center transition-colors focus-within:ring-2 focus-within:ring-ring",
          isDragOver
            ? "border-primary bg-primary/10"
            : "border-input bg-card hover:border-primary/60 hover:bg-accent/40",
          uploadProgress && "pointer-events-none opacity-75"
        )}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.txt,.md"
          disabled={uploadProgress !== null}
          className="sr-only"
          aria-label="選擇要匯入知識庫的文件檔案"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) {
              void onUploadFiles(e.target.files);
              e.target.value = "";
            }
          }}
        />
        {uploadProgress ? (
          <div className="w-full space-y-1.5">
            <div className="flex items-center justify-center gap-1.5 text-xs font-medium text-primary">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span className="tabular-nums">
                匯入中 {uploadProgress.current} / {uploadProgress.total}
              </span>
            </div>
            <p className="truncate text-[11px] text-muted-foreground">
              {uploadProgress.filename}
            </p>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full bg-primary transition-all duration-300"
                style={{
                  width: `${Math.round(
                    (uploadProgress.current / uploadProgress.total) * 100
                  )}%`,
                }}
              />
            </div>
          </div>
        ) : (
          <>
            <div className="flex items-center gap-1.5 text-xs font-medium text-foreground">
              <UploadCloud
                className="h-4 w-4 text-primary"
                aria-hidden="true"
              />
              <span>拖曳或點此匯入文件（可多選）</span>
            </div>
            <span className="text-[11px] text-muted-foreground">
              支援 PDF、TXT、MD（單檔 10 MB 以內）
            </span>
          </>
        )}
      </label>

      {/* 剛匯入檔案的抽取結果確認卡（可修正或移除） */}
      {recentUploads.length > 0 && (
        <section
          aria-label="匯入抽取確認卡"
          className="space-y-2 rounded-lg border border-primary/35 bg-secondary/50 p-2.5"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
              <FilePlus2
                className="h-3.5 w-3.5 text-primary"
                aria-hidden="true"
              />
              <span>匯入抽取確認</span>
              <span className="tabular-nums text-[11px] font-normal text-muted-foreground">
                新增 {addedCount}・重複 {dupCount}・失敗 {errCount}
              </span>
            </div>
            <button
              type="button"
              onClick={onClearRecent}
              aria-label="全部收合匯入確認卡"
              className="inline-flex min-h-[28px] items-center rounded px-1.5 text-[11px] text-muted-foreground hover:bg-background hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              全部收合
            </button>
          </div>

          <div className="space-y-2">
            {recentUploads.map((item, idx) => {
              if (item.status === "added" && item.doc) {
                const doc = item.doc;
                const docId = doc.id;
                const missingDate = !doc.effective_date && !doc.announce_date;
                const isEditing = editingDocId === docId;
                const isRemoving = removingId === docId;
                const removeError = removeErrors[docId];

                return (
                  <div
                    key={`added-${docId}`}
                    className="rounded-md border border-border bg-card p-2.5 shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenDocViewer(docId)}
                        className="text-left hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
                      >
                        <div className="text-xs font-semibold text-foreground leading-snug">
                          {doc.title}
                        </div>
                        <div className="text-[11px] text-muted-foreground break-all">
                          {doc.filename}
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => onDismissRecent(idx)}
                        aria-label={`關閉 ${doc.filename} 確認卡`}
                        className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>

                    {/* 自動抽取的版本與日期標籤 */}
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] tabular-nums">
                      {doc.version && (
                        <span className="rounded bg-muted px-1.5 py-0.5 text-foreground">
                          版本 {doc.version}
                        </span>
                      )}
                      {doc.effective_date && (
                        <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
                          生效 {doc.effective_date}
                        </span>
                      )}
                      {!doc.effective_date && doc.announce_date && (
                        <span className="rounded bg-sky-100 px-1.5 py-0.5 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200">
                          公告 {doc.announce_date}
                        </span>
                      )}
                      {missingDate && (
                        <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200">
                          <CalendarClock
                            className="h-3 w-3"
                            aria-hidden="true"
                          />
                          未抽到日期，建議補填
                        </span>
                      )}
                      {doc.tags.map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-primary/10 px-1.5 py-0.5 font-medium text-primary"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>

                    {item.message && item.message.includes("OCR") && (
                      <p className="mt-1 text-[11px] text-muted-foreground">
                        {item.message}
                      </p>
                    )}

                    {/* 確認、修正或立即移除操作 */}
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => onDismissRecent(idx)}
                        className="inline-flex min-h-[28px] items-center gap-1 rounded border border-emerald-600/30 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-900 hover:bg-emerald-100 dark:bg-emerald-950/50 dark:text-emerald-200 dark:hover:bg-emerald-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <Check className="h-3 w-3" aria-hidden="true" />
                        確認無誤
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setEditingDocId(isEditing ? null : docId)
                        }
                        className="inline-flex min-h-[28px] items-center gap-1 rounded border border-border bg-background px-2 py-0.5 text-[11px] font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <Edit3 className="h-3 w-3" aria-hidden="true" />
                        修正版本資訊
                      </button>
                      <button
                        type="button"
                        disabled={isRemoving}
                        onClick={async () => {
                          setRemovingId(docId);
                          setRemoveErrors((prev) => {
                            if (!(docId in prev)) return prev;
                            const next = { ...prev };
                            delete next[docId];
                            return next;
                          });
                          const res = await onDeleteDoc(docId);
                          setRemovingId(null);
                          if (!res.ok) {
                            setRemoveErrors((prev) => ({
                              ...prev,
                              [docId]: res.error ?? "移除失敗",
                            }));
                          }
                        }}
                        className="ml-auto inline-flex min-h-[28px] items-center gap-1 rounded border border-destructive/30 bg-destructive/10 px-2 py-0.5 text-[11px] font-medium text-destructive hover:bg-destructive/20 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <Trash2 className="h-3 w-3" aria-hidden="true" />
                        {isRemoving ? "移除中…" : "一秒移除"}
                      </button>
                    </div>

                    {removeError && (
                      <p
                        role="alert"
                        className="mt-1.5 text-[11px] font-medium text-destructive"
                      >
                        {removeError}
                      </p>
                    )}

                    {isEditing && (
                      <QuickEditForm
                        result={item}
                        onCancel={() => setEditingDocId(null)}
                        onSave={onUpdateMeta}
                      />
                    )}
                  </div>
                );
              }

              // 重複匯入或解析失敗提示
              const isErr = item.status === "error";
              return (
                <div
                  key={`${item.status}-${item.filename}-${item.message}`}
                  className={cn(
                    "flex items-start justify-between gap-2 rounded-md border px-2.5 py-2 text-xs",
                    isErr
                      ? "border-destructive/40 bg-destructive/10 text-destructive"
                      : "border-border bg-card text-muted-foreground"
                  )}
                >
                  <div className="flex items-start gap-1.5 min-w-0">
                    <AlertCircle
                      className="mt-0.5 h-3.5 w-3.5 shrink-0"
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <div className="truncate font-medium text-foreground">
                        {item.filename}
                      </div>
                      <div className="text-[11px]">{item.message}</div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onDismissRecent(idx)}
                    aria-label={`關閉 ${item.filename} 提示`}
                    className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded hover:bg-background/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
