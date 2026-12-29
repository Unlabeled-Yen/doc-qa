// 右欄文件全文檢視：載入指定文件的全文段落，並記住要捲動到的頁碼與要標亮的文字。
import { useCallback, useEffect, useRef, useState } from "react";
import type { DocumentDetail } from "@/types/api";
import { normalizeDocument } from "@/lib/documents";

interface UseDocViewerOptions {
  /** 開啟全文時呼叫（例如切到右欄「全文」分頁並展開右欄） */
  onOpen?: () => void;
  /** 正在檢視的文件被關閉時呼叫（例如切回「引用依據」分頁） */
  onClose?: () => void;
}

export function useDocViewer(options: UseDocViewerOptions = {}) {
  const optionsRef = useRef(options);
  useEffect(() => {
    optionsRef.current = options;
  });

  const [docViewerDoc, setDocViewerDoc] = useState<DocumentDetail | null>(null);
  const [docViewerLoading, setDocViewerLoading] = useState(false);
  const [docViewerError, setDocViewerError] = useState<string | null>(null);
  const [docViewerTargetPage, setDocViewerTargetPage] = useState<number | null>(
    null
  );
  const [docViewerHighlight, setDocViewerHighlight] = useState("");

  // 連續點選多份文件時，只採用最後一次請求的結果
  const requestSeqRef = useRef(0);
  // 供 reloadIfShowing 取得目前檢視狀態，不必把這些 state 放進依賴
  const viewerStateRef = useRef({
    docId: null as number | null,
    targetPage: null as number | null,
    highlight: "",
  });
  useEffect(() => {
    viewerStateRef.current = {
      docId: docViewerDoc?.id ?? null,
      targetPage: docViewerTargetPage,
      highlight: docViewerHighlight,
    };
  }, [docViewerDoc?.id, docViewerTargetPage, docViewerHighlight]);

  const openDocViewer = useCallback(
    async (docId: number, targetPage?: number | null, highlightText?: string) => {
      optionsRef.current.onOpen?.();
      setDocViewerTargetPage(targetPage ?? null);
      setDocViewerHighlight(highlightText ?? "");
      setDocViewerLoading(true);
      setDocViewerError(null);
      const seq = ++requestSeqRef.current;

      try {
        const res = await fetch(`/api/documents/${docId}`);
        if (!res.ok) {
          throw new Error(
            res.status === 404
              ? "找不到此文件（可能已被移除）。"
              : `讀取失敗（${res.status}）`
          );
        }
        const detail = (await res.json()) as DocumentDetail;
        if (seq !== requestSeqRef.current) return;
        setDocViewerDoc({ ...normalizeDocument(detail), chunks: detail.chunks ?? [] });
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        setDocViewerError(err instanceof Error ? err.message : "無法載入文件全文。");
      } finally {
        if (seq === requestSeqRef.current) setDocViewerLoading(false);
      }
    },
    []
  );

  /** 若目前正在檢視此文件，重新載入以反映修正後的版本資訊 */
  const reloadIfShowing = useCallback(
    (docId: number) => {
      const state = viewerStateRef.current;
      if (state.docId === docId) {
        void openDocViewer(docId, state.targetPage, state.highlight);
      }
    },
    [openDocViewer]
  );

  /** 若目前正在檢視此文件（例如剛被刪除），關閉全文檢視 */
  const closeIfShowing = useCallback((docId: number) => {
    if (viewerStateRef.current.docId === docId) {
      setDocViewerDoc(null);
      optionsRef.current.onClose?.();
    }
  }, []);

  return {
    docViewerDoc,
    docViewerLoading,
    docViewerError,
    docViewerTargetPage,
    docViewerHighlight,
    openDocViewer,
    reloadIfShowing,
    closeIfShowing,
  };
}
