from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=12000)


Sentiment = Literal["positive", "neutral", "negative"]


class Highlight(BaseModel):
    sentence: str = Field(min_length=1, max_length=600)
    emoji: str = Field(min_length=1, max_length=8)
    reason: str = Field(min_length=1, max_length=200)


class AnalyzeResult(BaseModel):
    summary_lines: list[str] = Field(min_length=4, max_length=4)
    sentiment: Sentiment
    sentiment_explanation: str = Field(min_length=1, max_length=400)
    highlights: list[Highlight] = Field(min_length=1, max_length=8)


class AnalyzeResponse(BaseModel):
    cache_hit: bool
    cached_at: datetime | None = None
    result: AnalyzeResult
    raw_provider: str = "openai"
    model: str
    latency_ms: int
    # For troubleshooting if needed (kept empty by default; do not return prompt).
    meta: dict[str, Any] = Field(default_factory=dict)

