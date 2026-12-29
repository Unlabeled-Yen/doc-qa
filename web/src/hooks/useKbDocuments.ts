// 左欄文件庫：文件清單載入、篩選排序、逐檔上傳、修正版本資訊與刪除。
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { DocumentItem, MetaPatch, UploadResult } from "@/types/api";
import {
  DOCUMENTS_LIST_URL,
  normalizeDocument,
  readErrorDetail,
} from "@/lib/documents";
import {
  countByStatus,
  filterAndSortDocuments,
  type KbExtFilter,
  type KbSortMode,
  type KbStatusFilter,
} from "@/lib/kb-filters";

export interface UploadProgressState {
  current: number;
  total: number;
  filename: string;
}

type ActionResult = { ok: boolean; error?: string };

/** 「匯入抽取確認」最多保留的筆數 */
const MAX_RECENT_UPLOADS = 20;

interface UseKbDocumentsOptions {
  /** 文件新增或刪除後呼叫（例如重新整理頂部的文件數統計） */
  onLibraryChanged?: () => Promise<void> | void;
  /** 文件版本資訊修正成功後呼叫（例如重新載入正在檢視的全文） */
  onDocumentUpdated?: (docId: number) => void;
  /** 文件刪除成功後呼叫（例如關閉正在檢視的全文） */
  onDocumentDeleted?: (docId: number) => void;
}

export function useKbDocuments(options: UseKbDocumentsOptions = {}) {
  // 以 ref 保存最新的回呼，讓下方的 useCallback 不必因回呼改變而重建
  const optionsRef = useRef(options);
  useEffect(() => {
    optionsRef.current = options;
  });

  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);
  const [docsError, setDocsError] = useState<string | null>(null);

  // 篩選條件
  const [kbKeyword, setKbKeyword] = useState("");
  const [kbStatusFilter, setKbStatusFilter] = useState<KbStatusFilter>("all");
  const [kbExtFilter, setKbExtFilter] = useState<KbExtFilter>("all");
  const [kbSortMode, setKbSortMode] = useState<KbSortMode>("default");
  const [kbFocusDocIds, setKbFocusDocIds] = useState<number[] | null>(null);

  // 上傳進度與剛匯入檔案的確認卡
  const [uploadProgress, setUploadProgress] =
    useState<UploadProgressState | null>(null);
  const [recentUploads, setRecentUploads] = useState<UploadResult[]>([]);

  /** 重新載入文件清單；成功時回傳最新清單，失敗回傳 null */
  const loadDocuments = useCallback(async (): Promise<DocumentItem[] | null> => {
    setIsLoadingDocs(true);
    setDocsError(null);
    try {
      const res = await fetch(DOCUMENTS_LIST_URL);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const fresh = ((await res.json()) as DocumentItem[]).map(
        normalizeDocument
      );
      setDocuments(fresh);
      return fresh;
    } catch {
      setDocsError("讀不到文件清單，後端服務可能已停止。");
      return null;
    } finally {
      setIsLoadingDocs(false);
    }
  }, []);

  const refreshDocuments = useCallback(async () => {
    await loadDocuments();
  }, [loadDocuments]);

  // 逐檔上傳：每個檔案各自更新進度，單一檔案失敗不影響其他檔案
  const uploadFiles = useCallback(
    async (fileList: FileList | File[]) => {
      const files = Array.from(fileList);
      if (files.length === 0 || uploadProgress !== null) return;

      const batchResults: UploadResult[] = [];
      for (let i = 0; i < files.length; i++) {
        const file = files[i];
        setUploadProgress({ current: i + 1, total: files.length, filename: file.name });
        const form = new FormData();
        form.append("files", file);

        let result: UploadResult;
        try {
          const res = await fetch("/api/documents", { method: "POST", body: form });
          if (!res.ok) {
            const detail = await readErrorDetail(
              res,
              `上傳失敗（HTTP ${res.status}）`
            );
            result = { status: "error", filename: file.name, message: detail };
          } else {
            const payload = (await res.json()) as UploadResult[] | UploadResult;
            const first = Array.isArray(payload) ? payload[0] : payload;
            result = first
              ? { ...first, doc: first.doc ? normalizeDocument(first.doc) : undefined }
              : { status: "error", filename: file.name, message: "伺服器未回傳匯入結果。" };
          }
        } catch {
          result = {
            status: "error",
            filename: file.name,
            message: "傳送失敗，請確認服務仍在執行。",
          };
        }
        batchResults.push(result);
      }

      setUploadProgress(null);
      setRecentUploads((prev) =>
        [...batchResults, ...prev].slice(0, MAX_RECENT_UPLOADS)
      );
      await Promise.all([loadDocuments(), optionsRef.current.onLibraryChanged?.()]);
    },
    [uploadProgress, loadDocuments]
  );

  const dismissRecentUpload = useCallback((index: number) => {
    setRecentUploads((prev) => prev.filter((_, idx) => idx !== index));
  }, []);

  const clearRecentUploads = useCallback(() => {
    setRecentUploads([]);
  }, []);

  const updateDocumentMeta = useCallback(
    async (docId: number, patch: MetaPatch): Promise<ActionResult> => {
      try {
        const res = await fetch(`/api/documents/${docId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(patch),
        });
        if (!res.ok) {
          const detail = await readErrorDetail(
            res,
            "更新失敗，請確認欄位格式（日期需為 YYYY-MM-DD）。"
          );
          return { ok: false, error: detail };
        }

        // 與初次載入使用同一個網址（含 Wiki），避免 Wiki 文件從左欄消失；同時更新頂部有效段落統計
        const [fresh] = await Promise.all([
          loadDocuments(),
          optionsRef.current.onLibraryChanged?.(),
        ]);
        const updated = fresh?.find((d) => d.id === docId);
        if (updated) {
          setRecentUploads((prev) =>
            prev.map((item) =>
              item.doc_id === docId || item.doc?.id === docId
                ? { ...item, doc: updated }
                : item
            )
          );
        }
        optionsRef.current.onDocumentUpdated?.(docId);
        return { ok: true };
      } catch {
        return { ok: false, error: "網路連線異常，無法儲存修正。" };
      }
    },
    [loadDocuments]
  );

  const deleteDocument = useCallback(
    async (docId: number): Promise<ActionResult> => {
      try {
        const res = await fetch(`/api/documents/${docId}`, { method: "DELETE" });
        if (!res.ok) {
          const detail = await readErrorDetail(
            res,
            `刪除失敗（HTTP ${res.status}）`
          );
          return { ok: false, error: detail };
        }
        setRecentUploads((prev) =>
          prev.filter((item) => item.doc_id !== docId && item.doc?.id !== docId)
        );
        optionsRef.current.onDocumentDeleted?.(docId);
        await Promise.all([loadDocuments(), optionsRef.current.onLibraryChanged?.()]);
        return { ok: true };
      } catch {
        return { ok: false, error: "無法連線至伺服器，移除失敗。" };
      }
    },
    [loadDocuments]
  );

  /** 清除其他篩選，只顯示指定的文件（用於「在左欄篩出矛盾文件」） */
  const focusDocuments = useCallback((docIds: number[]): boolean => {
    const unique = Array.from(new Set(docIds.filter((id) => id > 0)));
    if (unique.length === 0) return false;
    setKbKeyword("");
    setKbStatusFilter("all");
    setKbExtFilter("all");
    setKbSortMode("default");
    setKbFocusDocIds(unique);
    return true;
  }, []);

  const clearAllKbFilters = useCallback(() => {
    setKbKeyword("");
    setKbStatusFilter("all");
    setKbExtFilter("all");
    setKbSortMode("default");
    setKbFocusDocIds(null);
  }, []);

  const statusCounts = useMemo(() => countByStatus(documents), [documents]);

  const filteredDocuments = useMemo(
    () =>
      filterAndSortDocuments(documents, {
        keyword: kbKeyword,
        statusFilter: kbStatusFilter,
        extFilter: kbExtFilter,
        sortMode: kbSortMode,
        focusDocIds: kbFocusDocIds,
      }),
    [documents, kbKeyword, kbStatusFilter, kbExtFilter, kbSortMode, kbFocusDocIds]
  );

  return {
    documents,
    filteredDocuments,
    statusCounts,
    isLoadingDocs,
    docsError,
    refreshDocuments,
    kbKeyword,
    setKbKeyword,
    kbStatusFilter,
    setKbStatusFilter,
    kbExtFilter,
    setKbExtFilter,
    kbSortMode,
    setKbSortMode,
    kbFocusDocIds,
    setKbFocusDocIds,
    clearAllKbFilters,
    focusDocuments,
    uploadProgress,
    recentUploads,
    uploadFiles,
    dismissRecentUpload,
    clearRecentUploads,
    updateDocumentMeta,
    deleteDocument,
  };
}
