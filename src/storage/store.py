from __future__ import annotations
import json
from pathlib import Path

from src.models.raw_message import RawMessage
from src.models.extracted_rule import ExtractedRule
from src.models.skill import Skill


def save_messages(messages: list[RawMessage], path: Path) -> None:
    """Write a list of RawMessage instances to a JSON file.

    Serializes using model_dump_json() for each message. Creates parent
    directories if they do not exist.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    json_array = "[" + ",".join(m.model_dump_json() for m in messages) + "]"
    path.write_text(json_array, encoding="utf-8")


def load_messages(path: Path) -> list[RawMessage]:
    """Read a JSON file produced by save_messages() and return RawMessage instances."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [RawMessage.model_validate(item) for item in raw]


def save_rules(rules: list[ExtractedRule], path: Path) -> None:
    """Write a list of ExtractedRule instances to a JSON file.

    Uses the same pattern as save_messages(): raw JSON array via model_dump_json().
    Output path convention: output/extracted/{source_stem}.json
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    json_array = "[" + ",".join(r.model_dump_json() for r in rules) + "]"
    path.write_text(json_array, encoding="utf-8")


def load_rules(path: Path) -> list[ExtractedRule]:
    """Read a JSON file produced by save_rules() and return ExtractedRule instances."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [ExtractedRule.model_validate(item) for item in raw]


def save_skill(skill: Skill, skills_dir: Path) -> Path:
    """Write a Skill to skills/{skill_name}.json. Creates dir if missing. Returns path written."""
    skills_dir.mkdir(parents=True, exist_ok=True)
    out_path = skills_dir / f"{skill.skill_name}.json"
    out_path.write_text(skill.model_dump_json(indent=2), encoding="utf-8")
    return out_path


def load_skill(path: Path) -> Skill:
    """Read a JSON file produced by save_skill() and return a Skill instance."""
    return Skill.model_validate_json(path.read_text(encoding="utf-8"))
