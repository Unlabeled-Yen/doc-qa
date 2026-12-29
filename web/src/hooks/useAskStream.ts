// 問答串流：送出問題、逐行解析後端回傳的 NDJSON 進度與結果，並管理追問脈絡與提問紀錄。
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { readErrorDetail } from "@/lib/documents";
import type { AskResult, AskStage, AskStreamEvent } from "@/types/api";

export interface QaSessionEntry {
  id: string;
  result: AskResult;
  createdAt: number;
}

/** 追問模式下帶給後端的前文題數上限 */
const MAX_HISTORY_TURNS = 3;

interface UseAskStreamOptions {
  /** 開始提問時呼叫（例如把右欄切回「引用依據」） */
  onAskStart?: () => void;
}

function parseStreamLine(line: string): AskStreamEvent | null {
  const trimmed = line.trim();
  if (!trimmed) return null;
  try {
    return JSON.parse(trimmed) as AskStreamEvent;
  } catch {
    // 單行格式錯誤只略過該行，不讓整個回答作廢
    console.warn("[docqa] 略過無法解析的串流資料：", trimmed.slice(0, 200));
    return null;
  }
}

export function useAskStream(options: UseAskStreamOptions = {}) {
  const optionsRef = useRef(options);
  useEffect(() => {
    optionsRef.current = options;
  });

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

  // 元件卸載時中止進行中的提問，避免背景請求持續執行
  useEffect(() => {
    return () => askAbortRef.current?.abort();
  }, []);

  const activeResult = useMemo(() => {
    if (!activeSessionId) return null;
    return sessions.find((s) => s.id === activeSessionId)?.result ?? null;
  }, [sessions, activeSessionId]);

  const askQuestion = useCallback(
    async (rawQuestion: string, askOptions?: { asNewTopic?: boolean }) => {
      const question = rawQuestion.trim();
      if (!question || isAsking) return;

      askAbortRef.current?.abort();
      const controller = new AbortController();
      askAbortRef.current = controller;

      const useHistory = askOptions?.asNewTopic ? false : followUpMode;
      const payloadHistory = useHistory ? history : [];

      setIsAsking(true);
      setAskingQuestion(question);
      setAskError(null);
      setCurrentStage("search");
      setStageMessage("正在準備混合檢索…");
      setElapsedSeconds(0);
      setActiveSourceN(null);
      optionsRef.current.onAskStart?.();

      const startedAt = Date.now();
      const timer = window.setInterval(() => {
        setElapsedSeconds(Math.round((Date.now() - startedAt) / 1000));
      }, 1000);

      let failure = "";
      let finalResult: AskResult | null = null;

      const handleEvent = (event: AskStreamEvent | null) => {
        if (!event) return;
        if (event.type === "progress") {
          setCurrentStage(event.stage);
          setStageMessage(event.message);
        } else if (event.type === "error") {
          failure = event.message;
        } else if (event.type === "result") {
          finalResult = event.result;
        }
      };

      try {
        const response = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, history: payloadHistory }),
          signal: controller.signal,
        });
        if (!response.ok) {
          failure = await readErrorDetail(
            response,
            `請求失敗（HTTP ${response.status}）`
          );
        } else if (!response.body) {
          failure = "伺服器未回傳串流內容。";
        } else {
          const reader = response.body
            .pipeThrough(new TextDecoderStream())
            .getReader();
          let buffer = "";
          while (true) {
            const chunk = await reader.read();
            if (chunk.value) {
              buffer += chunk.value;
              const lines = buffer.split("\n");
              buffer = lines.pop() ?? "";
              for (const line of lines) handleEvent(parseStreamLine(line));
            }
            if (chunk.done) {
              handleEvent(parseStreamLine(buffer));
              break;
            }
          }
        }
      } catch (err) {
        if (
          controller.signal.aborted ||
          (err instanceof DOMException && err.name === "AbortError")
        ) {
          window.clearInterval(timer);
          if (askAbortRef.current === controller) {
            setIsAsking(false);
          }
          return;
        }
        failure = "無法取得回答，請確認後端服務與模型服務是否仍在執行。";
      }

      window.clearInterval(timer);
      if (askAbortRef.current !== controller) return;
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
          setHistory((prev) => [...prev, nextContext].slice(-MAX_HISTORY_TURNS));
        } else {
          setHistory([nextContext]);
        }
      } else {
        setAskError(failure || "沒有收到回答結果，請再試一次。");
      }
    },
    [isAsking, followUpMode, history]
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
  }, []);

  return {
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
    setActiveSourceN,
  };
}
