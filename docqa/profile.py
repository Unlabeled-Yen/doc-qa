"""知識庫設定檔：範例知識庫專屬的資料（範例題、Wiki 分流規則）放在 samples/profiles/，不寫進程式。

為什麼分開：程式只放通用邏輯；跟特定語料有關的規則屬於資料設定，換知識庫時換一份設定即可，
也讓人一眼看出哪些規則是針對範例語料寫的。
"""

import json
from functools import lru_cache
from pathlib import Path

from . import config


def current() -> dict:
    """目前知識庫的設定；沒有設定檔時回傳空 dict（全部走通用預設）。"""
    path = config.KB_PROFILES.get(config.KB)
    if path is None or not path.is_file():
        return {}
    return _load(path, path.stat().st_mtime_ns)


@lru_cache(maxsize=8)
def _load(path: Path, _mtime_ns: int) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
