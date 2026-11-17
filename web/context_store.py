"""群聊/会话上下文存储：QQ 消息、网页消息都可以写进来，供分析使用。"""
from __future__ import annotations

import json
import threading
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "context.json"
LIMIT = 200


class ContextStore:
    def __init__(self, path: Path = DATA, limit: int = LIMIT) -> None:
        self.path = Path(path)
        self.limit = limit
        self.lock = threading.Lock()
        self.data: dict[str, list[dict]] = self._load()

    def _load(self) -> dict[str, list[dict]]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except Exception:
            return {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def add(self, key: str, item: dict) -> None:
        with self.lock:
            arr = self.data.setdefault(key, [])
            arr.append(item)
            del arr[: -self.limit]
            self._save()

    def get(self, key: str, limit: int = 20) -> list[dict]:
        with self.lock:
            return list(self.data.get(key, []))[-limit:]

    def clear(self, key: str) -> None:
        with self.lock:
            self.data.pop(key, None)
            self._save()

    def keys(self) -> list[str]:
        with self.lock:
            return sorted(self.data.keys())


store = ContextStore()
