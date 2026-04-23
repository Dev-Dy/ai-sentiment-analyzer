from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.cache import MemoryTTLCache, compute_hash, get_cached, set_cached
from app.db.base import Base
from app.db.engine import create_engine, create_sessionmaker
from app.http_client import build_http_client
from app.logging_config import configure_logging
from app.models import AnalyzeRequest, AnalyzeResponse, AnalyzeResult
from app.openai_client import analyze_with_azure_openai, analyze_with_openai
from app.security import SecurityHeadersMiddleware
from app.settings import Settings, get_settings
from app.text_utils import normalize_text

log = logging.getLogger(__name__)


def _parse_origins(s: str) -> list[str]:
    return [o.strip() for o in s.split(",") if o.strip()]


_BOOT_SETTINGS = get_settings()
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=_BOOT_SETTINGS.redis_url or "memory://",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = _BOOT_SETTINGS
    configure_logging(settings.log_level)

    engine: AsyncEngine = create_engine(settings)
    SessionLocal: async_sessionmaker[AsyncSession] = create_sessionmaker(engine)
    http_client: httpx.AsyncClient = build_http_client()

    mem_cache = MemoryTTLCache(ttl_seconds=30)
    inflight: dict[str, asyncio.Future[AnalyzeResult]] = {}
    inflight_lock = asyncio.Lock()

    redis = None
    if settings.redis_url:
        try:
            import redis.asyncio as redis_async
            redis = redis_async.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            await redis.ping()
        except Exception:
            log.exception("redis_unavailable")
            redis = None

    app.state.settings = settings
    app.state.engine = engine
    app.state.SessionLocal = SessionLocal
    app.state.http_client = http_client
    app.state.mem_cache = mem_cache
    app.state.inflight = inflight
    app.state.inflight_lock = inflight_lock
    app.state.redis = redis


    try:
        if settings.sqlalchemy_database_url.startswith("sqlite"):
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        else:
            from alembic import command
            from alembic.config import Config

            alembic_cfg = Config("alembic.ini")
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, command.upgrade, alembic_cfg, "head")

    except Exception:
        log.exception("migration_failed")
        raise

    yield

    if redis is not None:
        try:
            await redis.aclose()
        except Exception:
            log.warning("redis_close_failed")

    await http_client.aclose()
    await engine.dispose()


app = FastAPI(title="AI Summary API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_origins(_BOOT_SETTINGS.api_cors_origins),
    allow_credentials=False,
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    max_age=600,
)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    t0 = time.perf_counter()
    resp = await call_next(request)
    dt = int((time.perf_counter() - t0) * 1000)
    log.info(
        "http_request",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status": resp.status_code,
            "latency_ms": dt,
        },
    )
    return resp


@app.get("/health")
async def health():
    return {"ok": True}


def get_cfg(request: Request) -> Settings:
    return request.app.state.settings


@app.post("/api/analyze")
@limiter.limit(f"{_BOOT_SETTINGS.api_rate_limit_per_minute}/minute")
async def analyze(
    req: AnalyzeRequest,
    request: Request,
    settings: Settings = Depends(get_cfg),
):
    normalized = normalize_text(req.text, max_chars=settings.api_max_input_chars)
    if not normalized:
        raise HTTPException(status_code=400, detail="empty_input")

    input_hash = compute_hash(normalized)
    model = settings.openai_model
    cache_key = f"analysis:{model}:{input_hash}"

    mem_cache: MemoryTTLCache = request.app.state.mem_cache
    mem_hit = mem_cache.get(f"{model}:{input_hash}")
    if mem_hit:
        return AnalyzeResponse(
            cache_hit=True,
            cached_at=mem_hit.created_at,
            result=mem_hit.result,
            model=model,
            latency_ms=0,
        )

    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        cached = await redis.get(cache_key)
        if cached:
            result = AnalyzeResult.model_validate_json(cached)
            return AnalyzeResponse(
                cache_hit=True,
                cached_at=None,
                result=result,
                model=model,
                latency_ms=0,
                meta={"cache": "redis"},
            )

    # 3) Postgres cache
    now_ts = time.time()
    SessionLocal = request.app.state.SessionLocal
    async with SessionLocal() as session:
        hit = await get_cached(
            session,
            input_hash=input_hash,
            model=model,
            now_ts=now_ts,
            ttl_seconds=settings.cache_ttl_seconds,
        )
        if hit:
            await session.commit()
            mem_cache.set(f"{model}:{input_hash}", hit.result, hit.created_at)
            return AnalyzeResponse(
                cache_hit=True,
                cached_at=hit.created_at,
                result=hit.result,
                model=model,
                latency_ms=0,
            )

    # 4) In-flight deduplication
    inflight_lock: asyncio.Lock = request.app.state.inflight_lock
    inflight: dict[str, asyncio.Future[AnalyzeResult]] = request.app.state.inflight
    inflight_key = f"{model}:{input_hash}"

    async with inflight_lock:
        existing = inflight.get(inflight_key)
        if existing:
            result = await existing
            return AnalyzeResponse(cache_hit=True, cached_at=None, result=result, model=model, latency_ms=0)

        fut: asyncio.Future[AnalyzeResult] = asyncio.get_running_loop().create_future()
        inflight[inflight_key] = fut

    http_client = request.app.state.http_client

    try:
        MAX_LLM_CHARS = 4000
        llm_input = normalized[:MAX_LLM_CHARS]

        provider = "openai"
        provider_model = model

        if (
            settings.azure_openai_endpoint
            and settings.azure_openai_api_key
            and settings.azure_openai_deployment
        ):
            provider = "azure-openai"
            provider_model = settings.azure_openai_deployment
            result, latency_ms = await analyze_with_azure_openai(
                client=http_client,
                endpoint=settings.azure_openai_endpoint,
                api_key=settings.azure_openai_api_key,
                deployment=settings.azure_openai_deployment,
                api_version=settings.azure_openai_api_version,
                text=llm_input,
            )
        else:
            if not settings.openai_api_key:
                raise HTTPException(status_code=500, detail="missing_llm_credentials")

            result, latency_ms = await analyze_with_openai(
                client=http_client,
                api_key=settings.openai_api_key,
                model=model,
                text=llm_input,
            )

        async with SessionLocal() as session:
            created_at = await set_cached(
                session,
                input_hash=input_hash,
                model=model,
                normalized_text=normalized,
                result=result,
            )
            await session.commit()

        mem_cache.set(inflight_key, result, created_at)

        # ✅ FIX 4: Safe future handling
        if not fut.done():
            fut.set_result(result)

        if redis is not None:
            await redis.setex(cache_key, settings.cache_ttl_seconds, result.model_dump_json())

        return AnalyzeResponse(
            cache_hit=False,
            cached_at=created_at,
            result=result,
            raw_provider=provider,
            model=provider_model,
            latency_ms=latency_ms,
        )

    except httpx.HTTPError as e:
        log.warning("openai_http_error", extra={"error": str(e)})
        if not fut.done():
            fut.set_exception(e)
        raise HTTPException(status_code=502, detail="upstream_error")

    except Exception as e:
        log.exception("analyze_failed")
        if not fut.done():
            fut.set_exception(e)
        raise HTTPException(status_code=500, detail="internal_error")

    finally:
        async with inflight_lock:
            inflight.pop(inflight_key, None)