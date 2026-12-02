"""Redis cache for SerpApi responses.

Flight and hotel prices change, so entries expire after 6 hours. If Redis is
down we log a warning and call the API directly: the cache saves quota, it
must never break a search.
"""
import hashlib
import json
import logging
import os

import redis

log = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 6 * 60 * 60
_client: redis.Redis | None = None


def client() -> redis.Redis:
    global _client
    if _client is None:
        url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        _client = redis.Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1)
    return _client


def cache_key(params: dict) -> str:
    """Stable key from the search parameters (never the API key)."""
    clean = {k: v for k, v in sorted(params.items()) if k != "api_key"}
    digest = hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()[:24]
    return f"serpapi:{clean.get('engine', 'unknown')}:{digest}"


def get(key: str) -> dict | None:
    try:
        raw = client().get(key)
    except redis.RedisError as e:
        log.warning("redis get failed, skipping cache: %s", e)
        return None
    return json.loads(raw) if raw else None


def set(key: str, value: dict) -> None:
    try:
        client().set(key, json.dumps(value), ex=CACHE_TTL_SECONDS)
    except redis.RedisError as e:
        log.warning("redis set failed, response not cached: %s", e)
