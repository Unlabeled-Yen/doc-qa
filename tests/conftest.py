"""測試不需要 Ollama：向量用「字元雜湊」假裝，模型回覆由各測試指定。"""

import hashlib

import numpy as np
import pytest

from docqa import config, llm, rerank, wiki
from docqa.pipeline import Index
from docqa.search import tokenize


def fake_embed(texts):
    matrix = np.zeros((len(texts), 256), dtype=np.float32)
    for row, text in enumerate(texts):
        for token in tokenize(text):
            matrix[row, int(hashlib.md5(token.encode()).hexdigest(), 16) % 256] += 1
    return matrix / np.clip(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9, None)


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """乾淨的資料庫＋假模型。回傳一個 dict，改 reply 就能指定模型回什麼。"""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "KB", "test")  # 不受開發者 .env 的 DOCQA_KB 影響；需要範例庫的測試自己再設
    monkeypatch.setattr(config, "MIN_VECTOR_SCORE", 0.05)
    monkeypatch.setattr(config, "PAIR_SIMILARITY", 0.5)
    state = {"reply": {"answerable": False, "missing": "沒有寫", "sentences": []}, "judge": True, "prompts": []}

    def fake_chat(system, user, schema):
        state["prompts"].append(user)
        if "answers" in schema["properties"]:
            return {"answers": state["judge"], "answer": ""}, {"input": 1, "output": 1}
        return state["reply"], {"input": 10, "output": 5}

    monkeypatch.setattr(llm, "embed", fake_embed)
    monkeypatch.setattr(llm, "chat_json", fake_chat)
    rerank.reset_cache()
    monkeypatch.setattr(rerank, "is_available", lambda: False)
    Index._cache = None
    wiki.WikiIndex.reset_cache()
    return state
