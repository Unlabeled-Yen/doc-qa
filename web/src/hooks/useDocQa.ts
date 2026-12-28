import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  AskResult,
  AskStage,
  AskStreamEvent,
  DocCategory,
  DocumentDetail,
  DocumentItem,
  HealthStatus,
  KbInfo,
  MetaPatch,
  ModelOption,
  ModelsResponse,
  UploadResult,
} from "@/types/api";

export type KbStatusFilter =
  | "all"
  | "active"
  | "amended"
  | "inactive"
  | "no_date"
  | "wiki";

export type KbExtFilter = "all" | ".pdf" | ".md" | ".txt";

export type KbSortMode = "default" | "date_desc" | "family";

export type RightTab = "citations" | "document";

export type ThemeMode = "light" | "dark";

export interface QaSessionEntry {
  id: string;
  result: AskResult;
  createdAt: number;
}

export interface UploadProgressState {
  current: number;
  total: number;
  filename: string;
}

const THEME_STORAGE_KEY = "docqa-theme";

function readInitialTheme(): ThemeMode {
  if (typeof window === "undefined") return "light";
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "dark" || saved === "light") return saved;
  } catch {
    // Ignore storage access errors in restricted contexts.
  }
  return "light";
}

function normalizeDocument(raw: DocumentItem): DocumentItem {
  const hasDate =
    raw.has_date ?? Boolean(raw.effective_date || raw.announce_date);
  let category: DocCategory | undefined = raw.category;
  if (!category) {
    if (raw.status === "void") category = "void";
    else if (raw.status === "draft") category = "draft";
    else category = "active";
  }
  return {
    ...raw,
    has_date: hasDate,
    category,
    family_key: raw.family_key ?? raw.title,
    has_raw_file: raw.has_raw_file ?? false,
    relations: raw.relations ?? [],
    tags: raw.tags ?? [],
    notes: raw.notes ?? [],
  };
}

export function getDocExtension(filename: string): string {
  const dot = filename.lastIndexOf(".");
  return dot >= 0 ? filename.slice(dot).toLowerCase() : "";
}

export function useDocQa() {
  // Theme state
  const [theme, setTheme] = useState<ThemeMode>(readInitialTheme);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle("dark", theme === "dark");
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage errors.
    }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  // Layout & responsive drawer state
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState(false);
  const [leftDrawerOpen, setLeftDrawerOpen] = useState(false);
  const [rightDrawerOpen, setRightDrawerOpen] = useState(false);
  const [rightTab, setRightTab] = useState<RightTab>("citations");

  // Knowledge base metadata, models & health
  const [info, setInfo] = useState<KbInfo | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [isCheckingHealth, setIsCheckingHealth] = useState(false);
  const [models, setModels] = useState<ModelOption[]>([]);
  const [isSwitchingModel, setIsSwitchingModel] = useState(false);
  const [modelError, setModelError] = useState<string | null>(null);

  // Documents list
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);
  const [docsError, setDocsError] = useState<string | null>(null);

  // KB Filters
  const [kbKeyword, setKbKeyword] = useState("");
  const [kbStatusFilter, setKbStatusFilter] = useState<KbStatusFilter>("all");
  const [kbExtFilter, setKbExtFilter] = useState<KbExtFilter>("all");
  const [kbSortMode, setKbSortMode] = useState<KbSortMode>("default");
  const [kbFocusDocIds, setKbFocusDocIds] = useState<number[] | null>(null);

  // Upload & Draft Mode Verification cards
  const [uploadProgress, setUploadProgress] =
    useState<UploadProgressState | null>(null);
  const [recentUploads, setRecentUploads] = useState<UploadResult[]>([]);

  // Document viewer (Analog Default)
  const [docViewerDoc, setDocViewerDoc] = useState<DocumentDetail | null>(null);
  const [docViewerLoading, setDocViewerLoading] = useState(false);
  const [docViewerError, setDocViewerError] = useState<string | null>(null);
  const [docViewerTargetPage, setDocViewerTargetPage] = useState<number | null>(
    null
  );
  const [docViewerHighlight, setDocViewerHighlight] = useState("");

  // Q&A, History, Streaming & Bi-directional Citations
  const [questionInput, setQuestionInput] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [followUpMode, setFollowUpMode] = useState(true);
  const [isAsking, setIsAsking] = useState(false);
  const [askingQuestion, setAskingQuestion] = useState<string | null>(null);
  const [currentStage, setCurrentStage] = useState<AskStage | null>(null);
  const [stageMessage, setStageMessage] = useState("");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [askError, setAskError] = useState<string | null>(null);
  const [sessions, setSessions] = useState<QaSessionEntry[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [activeSourceN, setActiveSourceN] = useState<number | null>(null);

  const askAbortRef = useRef<AbortController | null>(null);

  const activeResult = useMemo(() => {
    if (!activeSessionId) return null;
    return sessions.find((s) => s.id === activeSessionId)?.result ?? null;
  }, [sessions, activeSessionId]);

  const refreshInfo = useCallback(async () => {
    try {
      const res = await fetch("/api/info");
      if (!res.ok) return;
      const data = (await res.json()) as KbInfo;
      setInfo(data);
      if (data.name) {
        document.title = `${data.name}｜智慧文件問答與知識檢索系統`;
      }
    } catch {
      // Info failure is non-fatal; UI retains previous state.
    }
  }, []);

  const refreshHealth = useCallback(async () => {
    setIsCheckingHealth(true);
    try {
      const res = await fetch("/api/health");
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data = (await res.json()) as HealthStatus;
      setHealth(data);
    } catch {
      setHealth({
        ok: false,
        provider: "ollama",
        service_reachable: false,
        llm_model: info?.model ?? "qwen3.5:4b",
        llm_ready: false,
        embed_model: info?.embed_model ?? "bge-m3",
        embed_ready: false,
        message: "無法連線至本機健康檢查端點，請確認後端服務是否正在執行。",
      });
    } finally {
      setIsCheckingHealth(false);
    }
  }, [info?.model, info?.embed_model]);

  const refreshModels = useCallback(async () => {
    try {
      const res = await fetch("/api/models");
      if (!res.ok) return;
      const data = (await res.json()) as ModelsResponse;
      setModels(Array.isArray(data.models) ? data.models : []);
    } catch {
      // Models endpoint failure is non-fatal; UI retains current selection.
    }
  }, []);

  const refreshDocuments = useCallback(async () => {
    setIsLoadingDocs(true);
    setDocsError(null);
    try {
      const res = await fetch("/api/documents?include_wiki=true");
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const raw = (await res.json()) as DocumentItem[];
      setDocuments(raw.map(normalizeDocument));
    } catch {
      setDocsError("讀不到文件清單，後端服務可能已停止。");
    } finally {
      setIsLoadingDocs(false);
    }
  }, []);

  // Initial load
  useEffect(() => {
    void refreshInfo();
    void refreshHealth();
    void refreshModels();
    void refreshDocuments();
  }, [refreshInfo, refreshHealth, refreshModels, refreshDocuments]);

  // Sequential single-file upload so progress updates per file and one failure never blocks others
  const uploadFiles = useCallback(
    async (fileList: FileList | File[]) => {
      const files = Array.from(fileList);
      if (files.length === 0 || uploadProgress !== null) return;

      const batchResults: UploadResult[] = [];
      for (let i = 0; i < files.length; i++) {
        const file = files[i];
        setUploadProgress({
          current: i + 1,
          total: files.length,
          filename: file.name,
        });
        const form = new FormData();
        form.append("files", file);

        let result: UploadResult;
        try {
          const res = await fetch("/api/documents", {
            method: "POST",
            body: form,
          });
          if (!res.ok) {
            throw new Error(`HTTP ${res.status}`);
          }
          const payload = (await res.json()) as UploadResult[] | UploadResult;
          const first = Array.isArray(payload) ? payload[0] : payload;
          result = first
            ? {
                ...first,
                doc: first.doc ? normalizeDocument(first.doc) : undefined,
              }
            : {
                status: "error",
                filename: file.name,
                message: "伺服器未回傳匯入結果。",
              };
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
      setRecentUploads((prev) => [...batchResults, ...prev].slice(0, 20));
      await Promise.all([refreshDocuments(), refreshInfo()]);
    },
    [uploadProgress, refreshDocuments, refreshInfo]
  );

  const dismissRecentUpload = useCallback((index: number) => {
    setRecentUploads((prev) => prev.filter((_, idx) => idx !== index));
  }, []);

  const clearRecentUploads = useCallback(() => {
    setRecentUploads([]);
  }, []);

  // Analog Default: open full document viewer
  const openDocViewer = useCallback(
    async (
      docId: number,
      targetPage?: number | null,
      highlightText?: string
    ) => {
      setRightTab("document");
      setRightCollapsed(false);
      if (typeof window !== "undefined" && window.innerWidth < 1024) {
        setRightDrawerOpen(true);
      }
      setDocViewerTargetPage(targetPage ?? null);
      setDocViewerHighlight(highlightText ?? "");
      setDocViewerLoading(true);
      setDocViewerError(null);

      try {
        const res = await fetch(`/api/documents/${docId}`);
        if (!res.ok) {
          throw new Error(
            res.status === 404 ? "找不到此文件（可能已被移除）。" : `讀取失敗（${res.status}）`
          );
        }
        const detail = (await res.json()) as DocumentDetail;
        setDocViewerDoc({
          ...normalizeDocument(detail),
          chunks: detail.chunks ?? [],
        });
      } catch (err) {
        setDocViewerError(
          err instanceof Error ? err.message : "無法載入文件全文。"
        );
      } finally {
        setDocViewerLoading(false);
      }
    },
    []
  );

  const openDocViewerByFilename = useCallback(
    (filename: string, targetPage?: number | null) => {
      const target = documents.find((d) => d.filename === filename);
      if (target) {
        void openDocViewer(target.id, targetPage);
      }
    },
    [documents, openDocViewer]
  );

  const updateDocumentMeta = useCallback(
    async (
      docId: number,
      patch: MetaPatch
    ): Promise<{ ok: boolean; error?: string }> => {
      try {
        const res = await fetch(`/api/documents/${docId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(patch),
        });
        if (!res.ok) {
          let detail = "更新失敗，請確認欄位格式（日期需為 YYYY-MM-DD）。";
          try {
            const errBody = (await res.json()) as {
              detail?: string | Array<{ msg?: string }>;
              message?: string;
            };
            if (typeof errBody.detail === "string") detail = errBody.detail;
            else if (Array.isArray(errBody.detail) && errBody.detail[0]?.msg)
              detail = `格式錯誤：${errBody.detail[0].msg}`;
            else if (errBody.message) detail = errBody.message;
          } catch {
            // Keep default message.
          }
          return { ok: false, error: detail };
        }

        const resList = await fetch("/api/documents");
        if (resList.ok) {
          const fresh = ((await resList.json()) as DocumentItem[]).map(
            normalizeDocument
          );
          setDocuments(fresh);
          const updated = fresh.find((d) => d.id === docId);
          if (updated) {
            setRecentUploads((prev) =>
              prev.map((item) =>
                item.doc_id === docId || item.doc?.id === docId
                  ? { ...item, doc: updated }
                  : item
              )
            );
          }
        }
        if (docViewerDoc?.id === docId) {
          void openDocViewer(docId, docViewerTargetPage, docViewerHighlight);
        }
        return { ok: true };
      } catch {
        return { ok: false, error: "網路連線異常，無法儲存修正。" };
      }
    },
    [docViewerDoc?.id, docViewerTargetPage, docViewerHighlight, openDocViewer]
  );

  const deleteDocument = useCallback(
    async (docId: number): Promise<{ ok: boolean; error?: string }> => {
      try {
        const res = await fetch(`/api/documents/${docId}`, {
          method: "DELETE",
        });
        if (!res.ok) {
          return { ok: false, error: `刪除失敗（HTTP ${res.status}）` };
        }
        setRecentUploads((prev) =>
          prev.filter((item) => item.doc_id !== docId && item.doc?.id !== docId)
        );
        if (docViewerDoc?.id === docId) {
          setDocViewerDoc(null);
          setRightTab("citations");
        }
        await Promise.all([refreshDocuments(), refreshInfo()]);
        return { ok: true };
      } catch {
        return { ok: false, error: "無法連線至伺服器，移除失敗。" };
      }
    },
    [docViewerDoc?.id, refreshDocuments, refreshInfo]
  );

  // Ask question with NDJSON streaming
  const askQuestion = useCallback(
    async (rawQuestion: string, options?: { asNewTopic?: boolean }) => {
      const question = rawQuestion.trim();
      if (!question || isAsking) return;

      askAbortRef.current?.abort();
      const controller = new AbortController();
      askAbortRef.current = controller;

      const useHistory = options?.asNewTopic ? false : followUpMode;
      const payloadHistory = useHistory ? history : [];

      setIsAsking(true);
      setAskingQuestion(question);
      setAskError(null);
      setCurrentStage("search");
      setStageMessage("正在準備混合檢索…");
      setElapsedSeconds(0);
      setActiveSourceN(null);
      setRightTab("citations");

      const startedAt = Date.now();
      const timer = window.setInterval(() => {
        setElapsedSeconds(Math.round((Date.now() - startedAt) / 1000));
      }, 1000);

      let failure = "";
      let finalResult: AskResult | null = null;

      try {
        const response = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, history: payloadHistory }),
          signal: controller.signal,
        });

        if (!response.ok || !response.body) {
          throw new Error(`HTTP ${response.status}`);
        }

        const reader = response.body
          .pipeThrough(new TextDecoderStream())
          .getReader();
        let buffer = "";

        const processLine = (line: string) => {
          const trimmed = line.trim();
          if (!trimmed) return;
          const event = JSON.parse(trimmed) as AskStreamEvent;
          if (event.type === "progress") {
            setCurrentStage(event.stage);
            setStageMessage(event.message);
          } else if (event.type === "error") {
            failure = event.message;
          } else if (event.type === "result") {
            finalResult = event.result;
          }
        };

        while (true) {
          const chunk = await reader.read();
          if (chunk.value) {
            buffer += chunk.value;
            const lines = buffer.split("\n");
            buffer = lines.pop() ?? "";
            for (const line of lines) {
              processLine(line);
            }
          }
          if (chunk.done) {
            if (buffer.trim()) {
              processLine(buffer);
            }
            break;
          }
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          window.clearInterval(timer);
          setIsAsking(false);
          return;
        }
        failure = "無法取得回答，請確認後端服務與本機模型是否仍在執行。";
      }

      window.clearInterval(timer);
      setIsAsking(false);

      if (finalResult) {
        const resolved: AskResult = finalResult;
        const entry: QaSessionEntry = {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          result: resolved,
          createdAt: Date.now(),
        };
        setSessions((prev) => [...prev, entry]);
        setActiveSessionId(entry.id);
        setQuestionInput("");
        setAskError(null);

        const nextContext = resolved.standalone_question || question;
        if (useHistory) {
          setHistory((prev) => [...prev, nextContext].slice(-3));
        } else {
          setHistory([nextContext]);
        }
      } else {
        setAskError(failure || "沒有收到回答結果，請再試一次。");
      }
    },
    [isAsking, followUpMode, history]
  );

  const switchModel = useCallback(
    async (modelName: string): Promise<{ ok: boolean; error?: string }> => {
      const target = modelName.trim();
      if (!target || isSwitchingModel || isAsking) {
        return { ok: false, error: "目前無法切換模型" };
      }
      setIsSwitchingModel(true);
      setModelError(null);
      try {
        const res = await fetch("/api/model", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ model: target }),
        });
        if (!res.ok) {
          let detail = `切換模型失敗（HTTP ${res.status}）`;
          try {
            const errBody = (await res.json()) as {
              detail?: string;
              message?: string;
            };
            if (typeof errBody.detail === "string") detail = errBody.detail;
            else if (errBody.message) detail = errBody.message;
          } catch {
            // Keep default message.
          }
          setModelError(detail);
          return { ok: false, error: detail };
        }
        const updatedInfo = (await res.json()) as KbInfo;
        setInfo(updatedInfo);
        setModels((prev) =>
          prev.map((m) => ({ ...m, active: m.name === updatedInfo.model }))
        );
        await Promise.all([refreshModels(), refreshHealth()]);
        return { ok: true };
      } catch {
        const detail = "無法連線至後端服務，切換模型失敗。";
        setModelError(detail);
        return { ok: false, error: detail };
      } finally {
        setIsSwitchingModel(false);
      }
    },
    [isSwitchingModel, isAsking, refreshModels, refreshHealth]
  );

  const removeHistoryItem = useCallback((index: number) => {
    setHistory((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const resetConversation = useCallback(() => {
    askAbortRef.current?.abort();
    setIsAsking(false);
    setAskingQuestion(null);
    setAskError(null);
    setHistory([]);
    setQuestionInput("");
    setActiveSessionId(null);
    setActiveSourceN(null);
    setCurrentStage(null);
    setStageMessage("");
    setRightTab("citations");
  }, []);

  // Bi-directional citation sync
  const selectSource = useCallback((n: number) => {
    setActiveSourceN(n);
    setRightTab("citations");
    setRightCollapsed(false);
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setRightDrawerOpen(true);
    }
  }, []);

  // Focus specific conflict documents in left rail
  const focusConflictDocs = useCallback((docIds: number[]) => {
    const unique = Array.from(new Set(docIds.filter((id) => id > 0)));
    if (unique.length === 0) return;
    setKbKeyword("");
    setKbStatusFilter("all");
    setKbExtFilter("all");
    setKbSortMode("default");
    setKbFocusDocIds(unique);
    setLeftCollapsed(false);
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setLeftDrawerOpen(true);
    }
  }, []);

  const clearAllKbFilters = useCallback(() => {
    setKbKeyword("");
    setKbStatusFilter("all");
    setKbExtFilter("all");
    setKbSortMode("default");
    setKbFocusDocIds(null);
  }, []);

  // Status counts & filtered documents
  const statusCounts = useMemo(() => {
    const counts: Record<KbStatusFilter, number> = {
      all: 0,
      active: 0,
      amended: 0,
      inactive: 0,
      no_date: 0,
      wiki: 0,
    };
    for (const doc of documents) {
      const cat = doc.category ?? "active";
      if (cat === "wiki" || doc.id < 0) {
        counts.wiki++;
        continue;
      }
      counts.all++;
      if (cat === "active") counts.active++;
      else if (cat === "amended" || cat === "superseded") counts.amended++;
      else if (cat === "void" || cat === "draft" || cat === "pending")
        counts.inactive++;
      if (!doc.has_date) counts.no_date++;
    }
    return counts;
  }, [documents]);

  const filteredDocuments = useMemo(() => {
    const kw = kbKeyword.trim().toLowerCase();
    const filtered = documents.filter((doc) => {
      const isWiki = doc.category === "wiki" || doc.id < 0;
      if (kbFocusDocIds && !kbFocusDocIds.includes(doc.id)) {
        return false;
      }
      if (kbStatusFilter === "wiki") {
        if (!isWiki) return false;
      } else {
        if (isWiki && !kw) return false;
        if (kbStatusFilter !== "all") {
          if (isWiki) return false;
          const cat = doc.category ?? "active";
          if (kbStatusFilter === "active" && cat !== "active") return false;
          if (
            kbStatusFilter === "amended" &&
            cat !== "amended" &&
            cat !== "superseded"
          )
            return false;
          if (
            kbStatusFilter === "inactive" &&
            cat !== "void" &&
            cat !== "draft" &&
            cat !== "pending"
          )
            return false;
          if (kbStatusFilter === "no_date" && doc.has_date) return false;
        }
      }
      if (kbExtFilter !== "all") {
        if (getDocExtension(doc.filename) !== kbExtFilter) return false;
      }
      if (kw) {
        const haystack = [
          doc.title,
          doc.filename,
          doc.doc_no,
          ...(doc.tags ?? []),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(kw)) return false;
      }
      return true;
    });

    if (kbSortMode === "date_desc") {
      return [...filtered].sort((a, b) => {
        const da = a.effective_date || a.announce_date || "";
        const db = b.effective_date || b.announce_date || "";
        if (da === db) return b.id - a.id;
        return db.localeCompare(da);
      });
    }
    if (kbSortMode === "family") {
      return [...filtered].sort((a, b) => {
        const fa = a.family_key || a.title;
        const fb = b.family_key || b.title;
        const cmp = fa.localeCompare(fb, "zh-Hant");
        if (cmp !== 0) return cmp;
        const da = a.effective_date || a.announce_date || "";
        const db = b.effective_date || b.announce_date || "";
        return db.localeCompare(da);
      });
    }
    return filtered;
  }, [
    documents,
    kbFocusDocIds,
    kbStatusFilter,
    kbExtFilter,
    kbKeyword,
    kbSortMode,
  ]);

  return {
    // Theme
    theme,
    toggleTheme,

    // Layout & Drawers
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

    // Info, Models & Health
    info,
    health,
    isCheckingHealth,
    refreshHealth,
    models,
    isSwitchingModel,
    modelError,
    setModelError,
    refreshModels,
    switchModel,

    // Documents & Filters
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

    // Uploads & Draft Verification
    uploadProgress,
    recentUploads,
    uploadFiles,
    dismissRecentUpload,
    clearRecentUploads,

    // Document CRUD & Viewer
    updateDocumentMeta,
    deleteDocument,
    docViewerDoc,
    docViewerLoading,
    docViewerError,
    docViewerTargetPage,
    docViewerHighlight,
    openDocViewer,
    openDocViewerByFilename,

    // Q&A & Citations
    questionInput,
    setQuestionInput,
    history,
    removeHistoryItem,
    followUpMode,
    setFollowUpMode,
    isAsking,
    askingQuestion,
    currentStage,
    stageMessage,
    elapsedSeconds,
    askError,
    sessions,
    activeSessionId,
    setActiveSessionId,
    activeResult,
    askQuestion,
    resetConversation,
    activeSourceN,
    selectSource,
    focusConflictDocs,
  };
}
