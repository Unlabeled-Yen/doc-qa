// 知識庫資訊（/api/info）、可選模型（/api/models）、模型服務健康狀態（/api/health）與模型切換。
import { useCallback, useEffect, useRef, useState } from "react";
import type {
  HealthStatus,
  KbInfo,
  LlmProvider,
  ModelOption,
  ModelsResponse,
} from "@/types/api";
import { readErrorDetail } from "@/lib/documents";

type ActionResult = { ok: boolean; error?: string };

interface UseModelsOptions {
  /** 問答進行中不允許切換模型 */
  isAsking: boolean;
}

export function useModels({ isAsking }: UseModelsOptions) {
  const [info, setInfo] = useState<KbInfo | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [modelsProvider, setModelsProvider] = useState<LlmProvider | null>(null);
  // false 代表連後端的 /api/health 都打不到（不是模型本身的問題）
  const [backendReachable, setBackendReachable] = useState(true);
  const [isCheckingHealth, setIsCheckingHealth] = useState(false);
  const [models, setModels] = useState<ModelOption[]>([]);
  const [isSwitchingModel, setIsSwitchingModel] = useState(false);
  const [modelError, setModelError] = useState<string | null>(null);
  // 讀取 /api/info 或 /api/models 失敗時的非阻斷提示
  const [infoLoadError, setInfoLoadError] = useState<string | null>(null);
  const [modelsLoadError, setModelsLoadError] = useState<string | null>(null);

  // 健康檢查失敗時用最近一次的 info 填入模型名稱，避免 refreshHealth 依賴 info 而反覆重建
  const infoRef = useRef<KbInfo | null>(null);
  useEffect(() => {
    infoRef.current = info;
  }, [info]);

  const applyInfo = useCallback((data: KbInfo) => {
    setInfo(data);
    if (data.name) {
      document.title = `${data.name}｜智慧文件問答與知識檢索系統`;
    }
  }, []);

  const refreshInfo = useCallback(async () => {
    try {
      const res = await fetch("/api/info");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      applyInfo((await res.json()) as KbInfo);
      setInfoLoadError(null);
    } catch {
      setInfoLoadError("讀不到知識庫資訊，頂部統計與範例題可能不是最新狀態。");
    }
  }, [applyInfo]);

  const refreshHealth = useCallback(async () => {
    setIsCheckingHealth(true);
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setHealth((await res.json()) as HealthStatus);
      setBackendReachable(true);
    } catch {
      const current = infoRef.current;
      setBackendReachable(false);
      setHealth({
        ok: false,
        provider: current?.provider ?? "ollama",
        service_reachable: false,
        llm_model: current?.model ?? "",
        llm_ready: false,
        embed_model: current?.embed_model ?? "",
        embed_ready: false,
        message: "無法連線至後端健康檢查端點，請確認後端服務是否正在執行。",
      });
    } finally {
      setIsCheckingHealth(false);
    }
  }, []);

  const refreshModels = useCallback(async () => {
    try {
      const res = await fetch("/api/models");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = (await res.json()) as ModelsResponse;
      setModels(Array.isArray(data.models) ? data.models : []);
      if (data.provider === "ollama" || data.provider === "openai") {
        setModelsProvider(data.provider);
      }
      setModelsLoadError(null);
    } catch {
      setModelsLoadError("讀不到可用模型清單，暫時無法切換模型。");
    }
  }, []);

  const switchModel = useCallback(
    async (modelName: string): Promise<ActionResult> => {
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
          const detail = await readErrorDetail(
            res,
            `切換模型失敗（HTTP ${res.status}）`
          );
          setModelError(detail);
          return { ok: false, error: detail };
        }
        const updatedInfo = (await res.json()) as KbInfo;
        applyInfo(updatedInfo);
        // 模型清單本身不會因切換而改變，只需更新 active 標記
        setModels((prev) =>
          prev.map((m) => ({ ...m, active: m.name === updatedInfo.model }))
        );
        // 換了推理模型後，只需重新確認新模型是否就緒
        await refreshHealth();
        return { ok: true };
      } catch {
        const detail = "無法連線至後端服務，切換模型失敗。";
        setModelError(detail);
        return { ok: false, error: detail };
      } finally {
        setIsSwitchingModel(false);
      }
    },
    [isSwitchingModel, isAsking, applyInfo, refreshHealth]
  );

  const serviceNotice =
    [infoLoadError, modelsLoadError].filter(Boolean).join(" ") || null;

  const dismissServiceNotice = useCallback(() => {
    setInfoLoadError(null);
    setModelsLoadError(null);
  }, []);

  const provider: LlmProvider =
    health?.provider ?? info?.provider ?? modelsProvider ?? "ollama";

  return {
    info,
    health,
    provider,
    backendReachable,
    isCheckingHealth,
    refreshInfo,
    refreshHealth,
    models,
    isSwitchingModel,
    modelError,
    setModelError,
    refreshModels,
    switchModel,
    serviceNotice,
    dismissServiceNotice,
  };
}
