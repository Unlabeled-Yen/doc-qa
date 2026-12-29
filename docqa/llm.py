"""模型呼叫：向量（embedding）與生成（LLM）兩件事。

為什麼獨立成一個檔：換模型或改接雲端服務時，其他步驟都不用改。
預設走本機 Ollama；LLM_PROVIDER=openai 時改走 OpenAI 相容介面。
"""

import json
import logging

import httpx
import numpy as np

from . import config


class LLMError(RuntimeError):
    """模型服務連不上或回傳格式不對；訊息會直接顯示給使用者。"""


def _post(url: str, body: dict, headers: dict | None = None, timeout: int | None = None) -> dict:
    effective_timeout = config.LLM_TIMEOUT if timeout is None else timeout
    try:
        response = httpx.post(url, json=body, headers=headers, timeout=effective_timeout)
        response.raise_for_status()
        return response.json()
    except httpx.ConnectError as exc:
        if url.startswith(config.OLLAMA_URL):
            raise LLMError("連不上模型服務，請確認 Ollama 已啟動（ollama serve）。") from exc
        raise LLMError("連不上模型服務，請確認 OPENAI_BASE_URL 設定正確且服務可連線。") from exc
    except httpx.TimeoutException as exc:
        raise LLMError(f"模型回應超過 {effective_timeout} 秒，請稍後再試。") from exc
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        hint = "請確認模型已下載（ollama pull）。" if code == 404 and url.startswith(config.OLLAMA_URL) else ""
        raise LLMError(f"模型服務回傳錯誤 {code}。{hint}") from exc


def _is_embed_model(name: str, details: dict | None = None) -> bool:
    low = name.lower()
    base = low.split(":", 1)[0]
    embed_base = config.EMBED_MODEL.lower().split(":", 1)[0]
    if base == embed_base:
        return True
    if any(tok in low for tok in ("embed", "bge-", "rerank")):
        return True
    family = str((details or {}).get("family") or "").lower()
    return "bert" in family


def _same_model(a: str, b: str) -> bool:
    if a == b:
        return True
    if ":" not in a and b == f"{a}:latest":
        return True
    if ":" not in b and a == f"{b}:latest":
        return True
    return False


def _ollama_tags(timeout: float = 2.5) -> list[dict] | None:
    """讀取本機 Ollama 已下載的模型清單（/api/tags）；連不上時回傳 None。"""
    try:
        response = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=timeout)
        response.raise_for_status()
        entries = response.json().get("models", [])
    except Exception as exc:
        logging.debug("讀取 Ollama 模型清單失敗：%s", exc)
        return None
    return [e for e in entries if isinstance(e, dict)]


def ollama_model_names(timeout: float = 2.5) -> list[str] | None:
    """本機 Ollama 已下載的模型名稱；連不上時回傳 None。"""
    entries = _ollama_tags(timeout)
    if entries is None:
        return None
    return [str(e.get("name") or e.get("model") or "") for e in entries]


def model_installed(target: str, installed: list[str]) -> bool:
    """名稱比對時把「bge-m3」與「bge-m3:latest」視為同一個模型。"""
    if not target:
        return False
    if ":" not in target:
        return any(m == target or m.split(":", 1)[0] == target for m in installed)
    if target in installed:
        return True
    if target.endswith(":latest"):
        return target[:-7] in installed
    return False


def list_ollama_models() -> list[dict]:
    """查詢本機 Ollama 已下載的非 embedding 模型清單；失敗時回傳目前模型作為備援。"""
    fallback = [{"name": config.LLM_MODEL, "size_gb": 0.0, "is_embed": False, "active": True}]
    if config.LLM_PROVIDER != "ollama":
        return fallback
    entries = _ollama_tags()
    if entries is None:
        return fallback

    items: list[dict] = []
    for entry in entries:
        name = str(entry.get("name") or entry.get("model") or "").strip()
        if not name:
            continue
        details = entry.get("details") if isinstance(entry.get("details"), dict) else None
        if _is_embed_model(name, details):
            continue
        size_bytes = entry.get("size") or 0
        try:
            size_gb = round(float(size_bytes) / (1024**3), 2)
        except (TypeError, ValueError):
            size_gb = 0.0
        items.append(
            {
                "name": name,
                "size_gb": size_gb,
                "is_embed": False,
                "active": _same_model(name, config.LLM_MODEL),
            }
        )
    return items or fallback


def list_available_models() -> list[dict]:
    """回傳前端可切換的模型清單（本機 Ollama 已下載的生成模型）。"""
    return list_ollama_models()


def unload_model(model_name: str | None = None) -> bool:
    """呼叫 Ollama keep_alive=0 主動釋放指定模型佔用的記憶體。"""
    target = (model_name or config.LLM_MODEL).strip()
    if not target or config.LLM_PROVIDER != "ollama":
        return False
    try:
        response = httpx.post(
            f"{config.OLLAMA_URL}/api/generate",
            json={"model": target, "keep_alive": 0},
            timeout=10.0,
        )
        response.raise_for_status()
        return True
    except Exception as exc:
        logging.warning("卸載模型 %s 失敗：%s", target, exc)
        return False


def embed(texts: list[str]) -> np.ndarray:
    """把文字變成單位長度的向量，之後用內積就是 cosine 相似度。"""
    if not texts:
        return np.zeros((0, 1), dtype=np.float32)
    vectors: list[list[float]] = []
    for start in range(0, len(texts), 32):
        body = {"model": config.EMBED_MODEL, "input": texts[start : start + 32], "keep_alive": "30m"}
        vectors += _post(f"{config.OLLAMA_URL}/api/embed", body)["embeddings"]
    matrix = np.array(vectors, dtype=np.float32)
    return matrix / np.clip(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9, None)


def chat_json(system: str, user: str, schema: dict) -> tuple[dict, dict]:
    """要求模型照 JSON schema 回答。回傳（內容, token 用量）。

    本機小模型偶爾回傳不合法的 JSON（實測遇過），重試時微調溫度與亂數種子跳出截斷路徑。
    """
    for temperature, seed in ((0, 7), (0.2, 11)):
        content, tokens = _chat(system, user, schema, seed, temperature)
        try:
            return json.loads(content[content.find("{") : content.rfind("}") + 1]), tokens
        except json.JSONDecodeError:
            logging.warning("模型回傳不是合法 JSON（temp=%s, seed=%s）：%r", temperature, seed, content[:300])
    raise LLMError("模型回傳的格式不完整，請換個問法或再試一次。")


def _chat(system: str, user: str, schema: dict, seed: int, temperature: float = 0) -> tuple[str, dict]:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    if config.LLM_PROVIDER == "openai":
        messages[0]["content"] += "\n只輸出 JSON，格式：" + json.dumps(schema, ensure_ascii=False)
        data = _post(
            f"{config.OPENAI_BASE_URL}/chat/completions",
            {
                "model": config.LLM_MODEL,
                "messages": messages,
                "temperature": temperature,
                "response_format": {"type": "json_object"},
            },
            {"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
        )
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage") or {}
        tokens = {"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)}
    else:
        data = _post(
            f"{config.OLLAMA_URL}/api/chat",
            {
                "model": config.LLM_MODEL,
                "messages": messages,
                "stream": False,
                "think": False,  # 開啟 thinking 實測要多花一分鐘以上
                "format": schema,
                "keep_alive": "30m",
                "options": {
                    "temperature": temperature,
                    "seed": seed,
                    "num_ctx": config.LLM_NUM_CTX,
                    "num_predict": 900,
                },
            },
        )
        content = data["message"]["content"]
        tokens = {"input": data.get("prompt_eval_count", 0), "output": data.get("eval_count", 0)}
    return content, tokens
