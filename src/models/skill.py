from __future__ import annotations
import re
from pydantic import BaseModel, ConfigDict, field_validator


class Skill(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_name: str           # Slug-safe identifier; validated to lowercase_underscores
    version: int              # Monotonically incremented; start at 1 for new skills
    confidence_score: float   # Weighted average of winning candidate trust scores [0.0, 1.0]
    source_count: int         # Number of contributing ExtractedRules
    summary: str              # LLM-written plain-English description
    decision_rules: list[str] # Ordered list of rule statements as complete sentences
    conflicts_resolved: int   # Count of AUTO_RESOLVED ConflictGroups contributing to this skill
    source_urls: list[str]    # source_ts values from contributing ExtractedRules
    scope: str                # Domain scope inherited from contributing rules

    @field_validator("skill_name")
    @classmethod
    def validate_skill_name(cls, v: str) -> str:
        """Enforce lowercase underscore slug format."""
        return re.sub(r"[^a-z0-9_]", "_", v.lower()).strip("_")
