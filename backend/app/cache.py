from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables import AnalysisCache
from app.models import AnalyzeResult


def compute_hash(normalized_text: str) -> str:
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


@dataclass
class CacheHit:
    result: AnalyzeResult
    created_at: Any


class MemoryTTLCache:
    """
    Small in-process cache to reduce DB reads under high traffic.
    Safe for single-process; in multi-replica deployments DB remains source of truth.
    """

    def __init__(self, *, max_items: int = 2048, ttl_seconds: int = 60):
        self._max_items = max_items
        self._ttl = ttl_seconds
        self._data: dict[str, tuple[float, AnalyzeResult, Any]] = {}

    def get(self, key: str) -> CacheHit | None:
        v = self._data.get(key)
        if not v:
            return None
        expires_at, result, created_at = v
        if time.time() >= expires_at:
            self._data.pop(key, None)
            return None
        return CacheHit(result=result, created_at=created_at)

    def set(self, key: str, result: AnalyzeResult, created_at: Any) -> None:
        if len(self._data) >= self._max_items:
            # Simple eviction: drop an arbitrary key (fast and fine for this use).
            self._data.pop(next(iter(self._data)))
        self._data[key] = (time.time() + self._ttl, result, created_at)


async def get_cached(
    session: AsyncSession, *, input_hash: str, model: str, now_ts: float, ttl_seconds: int
) -> CacheHit | None:
    q = select(AnalysisCache).where(AnalysisCache.input_hash == input_hash, AnalysisCache.model == model)
    row = (await session.execute(q)).scalar_one_or_none()
    if not row:
        return None
    created_ts = row.created_at.timestamp()
    if now_ts - created_ts > ttl_seconds:
        return None

    # Best-effort counters; do not block request on these.
    await session.execute(
        update(AnalysisCache)
        .where(AnalysisCache.id == row.id)
        .values(access_count=AnalysisCache.access_count + 1)
    )
    return CacheHit(result=AnalyzeResult.model_validate(row.result_json), created_at=row.created_at)


async def set_cached(
    session: AsyncSession,
    *,
    input_hash: str,
    model: str,
    normalized_text: str,
    result: AnalyzeResult,
) -> Any:
    preview = normalized_text[:200]
    row = AnalysisCache(
        input_hash=input_hash,
        input_preview=preview,
        normalized_len=len(normalized_text),
        model=model,
        result_json=json.loads(result.model_dump_json()),
    )
    session.add(row)
    try:
        await session.flush()
        return row.created_at
    except IntegrityError:
        # Another request inserted the same key concurrently (multi-worker/replica).
        await session.rollback()
        q = select(AnalysisCache).where(AnalysisCache.input_hash == input_hash, AnalysisCache.model == model)
        existing = (await session.execute(q)).scalar_one()
        return existing.created_at

