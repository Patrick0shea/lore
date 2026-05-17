from __future__ import annotations
from pydantic import BaseModel, ConfigDict


class ExtractedRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str           # The rule as a human-readable complete sentence
    keywords: list[str]    # 2-5 lowercase topic keywords for conflict grouping
    scope: str             # Domain context: "enterprise pricing", "free-tier refunds", etc.
    source_ts: str         # Slack ts of the originating message — provenance link (EXTR-03)
    author_id: str         # Slack user ID — for trust scoring
    author_role: str | None  # From RawMessage.author_role; None if unmapped
    channel: str           # Source channel name
    timestamp: float       # Unix timestamp for recency scoring


class ExtractionBatch(BaseModel):
    """Wrapper returned by LLM for a single chunk of messages. Empty rules = no rules found."""
    model_config = ConfigDict(extra="forbid")

    rules: list[ExtractedRule]
