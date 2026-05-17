from __future__ import annotations
import json
from pathlib import Path
from pydantic import BaseModel, ConfigDict


class RoleConfig(BaseModel):
    """Maps Slack user IDs to explicit role weights in [0.0, 1.0].

    Example JSON:
        {"role_weights": {"U001": 0.9, "U002": 0.4}}
    """
    model_config = ConfigDict(extra="forbid")

    role_weights: dict[str, float]


def load_role_config(path: Path) -> RoleConfig:
    """Load role override JSON file. Raises ValidationError on malformed input."""
    return RoleConfig.model_validate_json(path.read_text(encoding="utf-8"))
