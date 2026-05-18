# src/pipeline/skill_compiler.py
from __future__ import annotations

from src.models.conflict import ConflictGroup
from src.models.extracted_rule import ExtractedRule
from src.models.skill import Skill

# TODO: deprecated model — migrate to claude-sonnet-4-6 before 2026-06-15
MODEL = "claude-sonnet-4-20250514"

COMPILE_SYSTEM_PROMPT = """You are a knowledge compiler. Given a set of resolved business rules, \
produce a structured Skill JSON that summarizes the authoritative process.

You will receive:
- A list of resolved rules (the winning rule from each conflict group, or single uncontested rules)
- The skill domain (scope)
- Fixed numeric fields that you must copy exactly as provided

Your output must:
- summary: 2-3 sentence plain-English description of what this skill governs
- decision_rules: ordered list of the rules as complete, self-contained sentences
- skill_name: a slug-safe lowercase identifier (underscores only, no spaces or punctuation)
- All other fields (version, confidence_score, source_count, conflicts_resolved, source_urls, scope): \
copy them exactly as provided in the input

Do not invent new rules. Do not omit any provided rules. Do not use markdown in rule strings."""


class SkillCompiler:
    """Compiles resolved ExtractedRules into a validated Skill JSON via LLM.

    Accepts a pre-constructed anthropic.Anthropic client for testability.
    Tests pass a MagicMock — no live API key required.
    """

    def __init__(self, client: object) -> None:
        self._client = client

    def compile(
        self,
        rules: list[ExtractedRule],
        conflict_groups: list[ConflictGroup],
    ) -> Skill:
        """Compile a set of resolved rules into a Skill.

        Args:
            rules: The winning/resolved rules that contribute to this skill.
            conflict_groups: The ConflictGroups associated with these rules.

        Returns:
            Validated Skill instance.

        Raises:
            pydantic.ValidationError: if the LLM output fails schema validation.
                This is intentional — callers should catch and display context.
        """
        scope = rules[0].scope if rules else "unknown"
        confidence_score = self._compute_confidence(conflict_groups)
        source_count = len(rules)
        conflicts_resolved = len(
            [g for g in conflict_groups if g.resolution_status == "AUTO_RESOLVED"]
        )
        source_urls = [r.source_ts for r in rules]

        # Read existing skill version if the file exists; pass version+1 in prompt
        version = self._get_next_version(scope)

        user_content = self._format_prompt(
            rules=rules,
            scope=scope,
            version=version,
            confidence_score=confidence_score,
            source_count=source_count,
            conflicts_resolved=conflicts_resolved,
            source_urls=source_urls,
        )

        response = self._client.messages.parse(
            model=MODEL,
            max_tokens=2048,
            temperature=0,
            system=COMPILE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
            output_format=Skill,
        )

        # ValidationError intentionally not caught — propagates to CLI caller
        return response.parsed_output

    def _get_next_version(self, scope: str) -> int:
        """Return version=1 for new skills, or existing.version+1 for re-compilation."""
        from pathlib import Path
        try:
            from src.storage.store import load_skill
            slug = scope.lower().replace(" ", "_")
            skill_path = Path("skills") / f"{slug}.json"
            if skill_path.exists():
                existing = load_skill(skill_path)
                return existing.version + 1
        except Exception:  # noqa: BLE001 — graceful fallback on any read/parse error
            pass
        return 1

    def _compute_confidence(self, conflict_groups: list[ConflictGroup]) -> float:
        """Weighted average trust score of winning candidates in AUTO_RESOLVED groups."""
        scores = []
        for group in conflict_groups:
            if group.resolution_status == "AUTO_RESOLVED" and group.winning_rule and group.candidates:
                winning = next(
                    (c for c in group.candidates if c.rule is group.winning_rule),
                    group.candidates[0],
                )
                scores.append(winning.trust.total_score)
        if not scores:
            return 1.0  # No conflict groups — uncontested rules have implicit full confidence
        return round(sum(scores) / len(scores), 4)

    def _format_prompt(
        self,
        rules: list[ExtractedRule],
        scope: str,
        version: int,
        confidence_score: float,
        source_count: int,
        conflicts_resolved: int,
        source_urls: list[str],
    ) -> str:
        lines = [
            f"Scope: {scope}",
            f"Version (fixed, copy exactly): {version}",
            f"Confidence score (fixed, copy exactly): {confidence_score}",
            f"Source count (fixed, copy exactly): {source_count}",
            f"Conflicts resolved (fixed, copy exactly): {conflicts_resolved}",
            f"Source URLs (fixed, copy exactly): {source_urls!r}",
            "",
            "Resolved rules to compile (copy all, in order, as decision_rules):",
        ]
        for i, rule in enumerate(rules, 1):
            lines.append(f"  {i}. {rule.content}")
        return "\n".join(lines)
