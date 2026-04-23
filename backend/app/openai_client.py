from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from app.models import AnalyzeResult

log = logging.getLogger(__name__)


SYSTEM_PROMPT = (
    "You are a careful analyst. Return ONLY valid JSON that matches the required schema. "
    "Do not include markdown, code fences, or extra keys."
)


def _schema_hint() -> dict[str, Any]:
    # A lightweight schema hint (not full JSON Schema) to keep the output stable.
    return {
        "summary_lines": ["string", "string", "string", "string"],
        "sentiment": "positive|neutral|negative",
        "sentiment_explanation": "string",
        "highlights": [{"sentence": "string", "emoji": "string", "reason": "string"}],
    }


async def analyze_with_openai(
    *,
    client: httpx.AsyncClient,
    api_key: str,
    model: str,
    text: str,
) -> tuple[AnalyzeResult, int]:
    """
    Calls OpenAI once and parses strict JSON.
    Returns (result, latency_ms).
    """
    t0 = time.perf_counter()
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    user_prompt = {
        "task": (
            "Given the input text, produce a 4-line summary, classify sentiment, and provide "
            "evidence sentences (verbatim) with an emoji and short reason for each. "
            "Highlights must be the sentences that most influenced the sentiment choice."
        ),
        "constraints": {
            "summary_lines_exactly": 4,
            "max_highlights": 6,
            "return_json_only": True,
        },
        "schema_hint": _schema_hint(),
        "text": text,
    }

    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(user_prompt, ensure_ascii=False)},
        ],
    }

    resp = await client.post(url, headers=headers, json=payload)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    resp.raise_for_status()
    data = resp.json()

    content = data["choices"][0]["message"]["content"]
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        log.warning("openai_invalid_json", extra={"content_preview": content[:200]})
        raise

    # Strictly validate shape.
    result = AnalyzeResult.model_validate(parsed)
    return result, latency_ms


def _clean_azure_endpoint(endpoint: str) -> str:
    e = endpoint.strip()
    # Accept either https://<name>.openai.azure.com or the full endpoint
    return e[:-1] if e.endswith("/") else e


async def analyze_with_azure_openai(
    *,
    client: httpx.AsyncClient,
    endpoint: str,
    api_key: str,
    deployment: str,
    api_version: str,
    text: str,
) -> tuple[AnalyzeResult, int]:
    """
    Calls Azure OpenAI Chat Completions and parses strict JSON.
    Returns (result, latency_ms).
    """
    t0 = time.perf_counter()
    base = _clean_azure_endpoint(endpoint)
    url = f"{base}/openai/deployments/{deployment}/chat/completions?api-version={api_version}"
    headers = {"api-key": api_key, "Content-Type": "application/json"}

    user_prompt = {
        "task": (
            "Given the input text, produce a 4-line summary, classify sentiment, and provide "
            "evidence sentences (verbatim) with an emoji and short reason for each. "
            "Highlights must be the sentences that most influenced the sentiment choice."
        ),
        "constraints": {
            "summary_lines_exactly": 4,
            "max_highlights": 6,
            "return_json_only": True,
        },
        "schema_hint": _schema_hint(),
        "text": text,
    }

    payload = {
        "temperature": 0.2,
        # Azure supports structured outputs on recent API versions; if unsupported, it will error.
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(user_prompt, ensure_ascii=False)},
        ],
    }

    resp = await client.post(url, headers=headers, json=payload)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    resp.raise_for_status()
    data = resp.json()

    content = data["choices"][0]["message"]["content"]
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        log.warning("azure_openai_invalid_json", extra={"content_preview": content[:200]})
        raise

    result = AnalyzeResult.model_validate(parsed)
    return result, latency_ms

