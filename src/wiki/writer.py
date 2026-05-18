from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from src.models.skill import Skill


class WikiWriter:
    """Pure-Python Markdown writer for skill wiki pages.

    No LLM calls. Uses f-string composition throughout.
    Satisfies WIKI-01 (write_skill_page), WIKI-02 (update_index), WIKI-03 (append_log).
    """

    def __init__(self, wiki_dir: Path) -> None:
        self.wiki_dir = wiki_dir
        self.processes_dir = wiki_dir / "processes"
        self.index_path = wiki_dir / "index.md"
        self.log_path = wiki_dir / "log.md"

    def write_skill_page(self, skill: Skill) -> Path:
        """Write wiki/processes/{skill_name}.md and return the path.  (WIKI-01)"""
        self.processes_dir.mkdir(parents=True, exist_ok=True)
        page_path = self.processes_dir / f"{skill.skill_name}.md"
        page_path.write_text(self._render_skill(skill), encoding="utf-8")
        return page_path

    def _render_skill(self, skill: Skill) -> str:
        """Render a Skill as a Markdown page string."""
        title = skill.skill_name.replace("_", " ").title()

        # Metadata block — each field on its own line with two trailing spaces (Markdown line break)
        meta_lines = [
            f"**Version:** {skill.version}  ",
            f"**Confidence:** {skill.confidence_score:.4f}  ",
            f"**Sources:** {skill.source_count}  ",
            f"**Conflicts resolved:** {skill.conflicts_resolved}  ",
            f"**Scope:** {skill.scope}  ",
        ]

        # Decision rules as bullets
        rule_bullets = "\n".join(f"- {rule}" for rule in skill.decision_rules)

        # Source references as bullets
        source_bullets = "\n".join(f"- {url}" for url in skill.source_urls)

        sections = [
            f"# {title}",
            "",
            "\n".join(meta_lines),
            "",
            "## Summary",
            "",
            skill.summary,
            "",
            "## Decision Rules",
            "",
            rule_bullets,
            "",
            "## Source References",
            "",
            source_bullets,
            "",
        ]

        return "\n".join(sections)

    def update_index(self, skill: Skill) -> None:
        """Append skill entry to wiki/index.md if not already present.  (WIKI-02)

        Idempotent: calling twice does not duplicate the entry.
        """
        self.wiki_dir.mkdir(parents=True, exist_ok=True)

        if self.index_path.exists():
            existing = self.index_path.read_text(encoding="utf-8")
        else:
            existing = "# Wiki Index\n"

        entry = f"- [{skill.skill_name}](processes/{skill.skill_name}.md)"
        if entry in existing:
            return  # already present — idempotent

        content = existing.rstrip() + "\n" + entry + "\n"
        self.index_path.write_text(content, encoding="utf-8")

    def append_log(self, skill: Skill) -> None:
        """Append a timestamped compilation entry to wiki/log.md.  (WIKI-03)

        Uses datetime.now(tz=timezone.utc) — NOT deprecated datetime.utcnow().
        """
        self.wiki_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(tz=timezone.utc).isoformat()
        entry = (
            f"- {timestamp}: Compiled skill `{skill.skill_name}` "
            f"(v{skill.version}, confidence={skill.confidence_score:.2f}, "
            f"sources={skill.source_count}, conflicts_resolved={skill.conflicts_resolved})\n"
        )
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(entry)
