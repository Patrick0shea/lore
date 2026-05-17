from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, ConfigDict
from src.models.extracted_rule import ExtractedRule


class TrustBreakdown(BaseModel):
    """Trust score decomposed into its three weighted components."""
    model_config = ConfigDict(extra="forbid")

    recency_component: float         # Normalised recency × 0.4
    role_component: float            # Role weight × 0.4
    corroboration_component: float   # Corroboration fraction × 0.2
    total_score: float               # Sum of all three components


class ConflictCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule: ExtractedRule
    trust: TrustBreakdown


class ConflictGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic_keyword: str                                      # Keyword that triggered grouping
    candidates: list[ConflictCandidate]
    resolution_status: Literal["AUTO_RESOLVED", "HUMAN_REQUIRED"]
    winning_rule: ExtractedRule | None  # Populated when AUTO_RESOLVED
