"""可插拔缓存：默认内存；配置 REDIS_URL 后自动用 Redis，故障降级内存。"""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

try:
    import redis  # type: ignore
except Exception:  # pragma: no cover - redis optional
    redis = None


class MemoryCache:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def _get(self, key: str):
        with self._lock:
            item = self._data.get(key)
            if not item:
                return None
            exp, value = item
            if exp and exp < time.time():
                self._data.pop(key, None)
                return None
            return value

    def get(self, key: str, default: Any = None) -> Any:
        value = self._get(key)
        return default if value is None else value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        exp = time.time() + ttl if ttl else 0
        with self._lock:
            self._data[key] = (exp, value)

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def incr(self, key: str, ttl: int) -> int:
        with self._lock:
            now = time.time()
            exp, value = self._data.get(key, (now + ttl, 0))
            if exp < now:
                exp, value = now + ttl, 0
            value = int(value) + 1
            self._data[key] = (exp, value)
            return value

    def get_json(self, key: str, default: Any = None) -> Any:
        raw = self.get(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        self.set(key, json.dumps(value, ensure_ascii=False), ttl)


class RedisCache(MemoryCache):
    def __init__(self, url: str) -> None:
        super().__init__()
        self._client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1.5)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            value = self._client.get(key)
            return default if value is None else value
        except Exception:
            return super().get(key, default)

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        try:
            self._client.set(key, value, ex=ttl)
        except Exception:
            super().set(key, value, ttl)

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except Exception:
            super().delete(key)

    def incr(self, key: str, ttl: int) -> int:
        try:
            n = int(self._client.incr(key))
            if n == 1:
                self._client.expire(key, ttl)
            return n
        except Exception:
            return super().incr(key, ttl)


def build_cache() -> MemoryCache:
    url = os.environ.get("REDIS_URL", "").strip()
    if url and redis is not None:
        try:
            cache = RedisCache(url)
            cache._client.ping()
            print(f"[cache] redis enabled: {url}")
            return cache
        except Exception as exc:  # noqa: BLE001
            print(f"[cache] redis unavailable, fallback memory: {str(exc)[:80]}")
    return MemoryCache()


CACHE = build_cache()
