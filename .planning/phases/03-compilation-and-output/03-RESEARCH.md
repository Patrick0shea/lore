# Phase 3: Compilation and Output - Research

**Researched:** 2026-05-18
**Domain:** LLM skill compilation, Pydantic-validated JSON output, Markdown wiki generation, CLI lint and query commands, file-based indexing
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| COMP-01 | System uses LLM to compile a set of resolved ExtractedRules into a structured Skill JSON following the Skill Pydantic model | `client.messages.parse(output_format=Skill)` — same pattern as RuleExtractor; Skill model designed to receive resolved rules as input context |
| COMP-02 | Skill JSON output is validated against the Skill Pydantic model before writing; invalid output triggers a visible error (not silent failure) | Pydantic ValidationError raised on parse failure; must be caught and printed with rule context before re-raising or exiting with code 1 |
| COMP-03 | System writes validated Skill JSON to skills/{skill_name}.json | `Path("skills") / f"{skill_name}.json"`; create directory if missing; `model_dump_json()` for serialization |
| WIKI-01 | System generates a human-readable Markdown wiki page per skill at wiki/processes/{skill_name}.md with: confidence score, version, source count, plain-English summary, decision rules as bullet points, conflicts resolved, source URLs | Pure Python string formatting; all required fields present on the Skill model; no template library needed at this scale |
| WIKI-02 | System updates wiki/index.md to include the new skill page after each generation | Read-then-write pattern: read existing index, append new entry if not present, write back; idempotent |
| WIKI-03 | System appends a timestamped entry to wiki/log.md after each compilation run | `datetime.utcnow().isoformat()` timestamp; append mode write to log.md |
| CLI-03 | User can run `python -m src.cli lint` to validate all files in skills/ against the Skill Pydantic schema and report any invalid files | Glob `skills/*.json`; `Skill.model_validate_json()` per file; collect errors; Rich table of pass/fail per file; exit code 1 if any failures |
| CLI-04 | User can run `python -m src.cli query "<text>"` to search skills/ and wiki/ for keyword matches and return matching content | Glob both dirs; substring match on lowercased content; print matching excerpts with file path context; Rich output |
</phase_requirements>

---

## Summary

Phase 3 completes the pipeline: resolved rules become structured Skill JSON files, wiki pages, and a lintable, queryable knowledge base. The compilation step uses the same `client.messages.parse()` pattern established in Phase 2 — the only new element is the Skill Pydantic model, which does not yet exist in code and must be designed to satisfy the WIKI-01 field requirements. The wiki, lint, and query subsystems are pure Python with no LLM dependency.

The Skill model must carry all fields that WIKI-01 requires: `confidence_score`, `version`, `source_count`, a `summary` string, `decision_rules` as a list, `conflicts_resolved` count or list, and `source_urls`. These fields are derived from the ConflictGroup and ExtractedRule data already on disk — the LLM's job is to synthesize them into a coherent summary and structured rules list, not to invent new data. The compilation prompt must provide the full resolved rule set plus context so the LLM can write a plain-English summary without hallucinating provenance.

The critical model deprecation is still live: `claude-sonnet-4-20250514` is confirmed deprecated with a June 15, 2026 retirement date (verified against official Anthropic model page). The existing `MODEL` constant in `rule_extractor.py` already has the TODO comment; the new Skill compiler must use the same constant or a shared module constant. The `messages.parse()` method still accepts `output_format` as a convenience parameter and continues to work unchanged.

**Primary recommendation:** Build in this order: (1) `Skill` Pydantic model in `src/models/skill.py`, (2) `SkillCompiler` class using `messages.parse()`, (3) `save_skill()` / `load_skill()` in `store.py`, (4) `WikiWriter` for Markdown generation and index/log updates, (5) `compile` CLI subcommand wiring all of the above, (6) `lint` and `query` CLI subcommands.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| anthropic | `>=0.102.0` | `messages.parse()` for Skill compilation | Already in pyproject.toml; same pattern as Phase 2 RuleExtractor |
| pydantic | `>=2.13.4` | Skill model definition and validation | Already in project; `extra="forbid"` enforces clean LLM output |
| rich | `>=15.0.0` | lint command pass/fail table; query command output | Already in project; follows Phase 2 CLI patterns |
| typer | `>=0.25.1` | `compile`, `lint`, `query` CLI subcommands | Already in project; extend existing `app` in `src/cli.py` |
| datetime (stdlib) | N/A | Timestamped entries in wiki/log.md | Standard library; `datetime.utcnow().isoformat()` |
| pathlib (stdlib) | N/A | Directory creation, glob for lint/query | Standard library; follows established project pattern |

### No New Dependencies Required
All libraries needed for Phase 3 are already declared in `pyproject.toml`. No package installation changes needed.

**Installation:**
```bash
# All dependencies already present from Phases 1 and 2
pip install -e ".[dev]"
```

---

## Architecture Patterns

### Recommended Project Structure Additions
```
src/
├── models/
│   ├── raw_message.py        # Phase 1 — unchanged
│   ├── extracted_rule.py     # Phase 2 — unchanged
│   ├── conflict.py           # Phase 2 — unchanged
│   └── skill.py              # NEW: Skill Pydantic model
├── pipeline/
│   ├── base_ingestor.py      # Phase 1 — unchanged
│   ├── slack_ingestor.py     # Phase 1 — unchanged
│   ├── rule_extractor.py     # Phase 2 — unchanged
│   └── skill_compiler.py     # NEW: SkillCompiler class
├── wiki/
│   └── writer.py             # NEW: WikiWriter (pure Python Markdown generation)
├── conflict/
│   └── resolver.py           # Phase 2 — unchanged
├── storage/
│   └── store.py              # Extended: add save_skill() / load_skill()
└── cli.py                    # Extended: add compile, lint, query subcommands

skills/                       # NEW: validated Skill JSON files
└── {skill_name}.json

wiki/                         # NEW: wiki Markdown files
├── index.md                  # Auto-updated after each compile run
├── log.md                    # Appended after each compile run
└── processes/
    └── {skill_name}.md       # Per-skill wiki page

tests/
├── test_skill_compiler.py    # NEW: 5 test cases with mocked Anthropic client
└── test_wiki_writer.py       # NEW: pure Python wiki generation tests
```

### Pattern 1: Skill Pydantic Model Design

The Skill model must carry all fields required by WIKI-01. Field design must fit what the LLM can realistically populate from resolved ExtractedRules.

```python
# src/models/skill.py
# Source: derived from WIKI-01 requirements and ExtractedRule field structure
from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field


class Skill(BaseModel):
    """Compiled knowledge artifact produced from resolved ExtractedRules.

    All fields required by WIKI-01 are present. The LLM populates summary
    and decision_rules; all other fields are derived from input data.
    """
    model_config = ConfigDict(extra="forbid")

    skill_name: str              # Slug-safe identifier: "enterprise_pricing"
    version: int                 # Monotonically incremented; start at 1
    confidence_score: float      # Weighted average of input rule trust scores [0.0, 1.0]
    source_count: int            # Number of source ExtractedRules compiled
    summary: str                 # Plain-English description of what this skill covers
    decision_rules: list[str]    # Ordered list of rule statements as complete sentences
    conflicts_resolved: int      # Count of ConflictGroups that were AUTO_RESOLVED into this skill
    source_urls: list[str]       # Slack message source_ts values from contributing rules
    scope: str                   # Domain scope inherited from contributing rules
```

**Why these fields:**
- `skill_name`: Required for file naming (COMP-03) and wiki page path (WIKI-01). Use underscore slug format.
- `version`: Required by WIKI-01. Start at 1 for new skills. The lint command can verify this is present.
- `confidence_score`: Required by WIKI-01. Computed as the mean of the `trust.total_score` values of the winning rules that fed into this skill.
- `source_count`: Required by WIKI-01. Count of unique ExtractedRules contributing to this skill.
- `summary`: Required by WIKI-01. LLM-written plain-English description.
- `decision_rules`: Required by WIKI-01 ("decision rules as bullet points"). LLM writes these as ordered sentences from the resolved rule set.
- `conflicts_resolved`: Required by WIKI-01 ("conflicts resolved"). Integer count of AUTO_RESOLVED conflict groups contributing to this skill.
- `source_urls`: Required by WIKI-01 ("source URLs"). Collect `source_ts` values from contributing ExtractedRules — these are the Slack message timestamps that serve as provenance links.
- `scope`: Inherited from the contributing rules' `scope` field. Provides domain context for the wiki page.

### Pattern 2: SkillCompiler Using messages.parse()

Same pattern as Phase 2's `RuleExtractor` — same SDK method, same Pydantic integration. The only difference is the input (resolved rules) and the output model (Skill).

```python
# src/pipeline/skill_compiler.py
# Source: mirrors src/pipeline/rule_extractor.py pattern; messages.parse() from
# https://platform.claude.com/docs/en/build-with-claude/structured-outputs
from __future__ import annotations
from src.models.conflict import ConflictGroup
from src.models.extracted_rule import ExtractedRule
from src.models.skill import Skill

MODEL = "claude-sonnet-4-20250514"  # TODO: deprecated, retirement June 15 2026 — migrate to claude-sonnet-4-6

COMPILE_SYSTEM_PROMPT = """You are a knowledge compiler. Given a set of resolved business rules,
produce a structured Skill JSON that summarizes the authoritative process.

You will receive:
- A list of resolved rules (the winning rule from each conflict group, or single uncontested rules)
- The skill domain (scope)

Your output must:
- summary: 2-3 sentence plain-English description of what this skill governs
- decision_rules: ordered list of the rules as complete, self-contained sentences
- skill_name: a slug-safe lowercase identifier (underscores, no spaces)
- All other fields are provided to you as fixed values — copy them exactly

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
            conflict_groups: The AUTO_RESOLVED ConflictGroups that produced these rules.

        Returns:
            Validated Skill instance.

        Raises:
            pydantic.ValidationError: if the LLM output fails schema validation.
        """
        scope = rules[0].scope if rules else "unknown"
        confidence_score = self._compute_confidence(conflict_groups)
        source_count = len(rules)
        conflicts_resolved = len([g for g in conflict_groups if g.resolution_status == "AUTO_RESOLVED"])
        source_urls = [r.source_ts for r in rules]

        user_content = self._format_rules(
            rules=rules,
            scope=scope,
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

        return response.parsed_output

    def _compute_confidence(self, conflict_groups: list[ConflictGroup]) -> float:
        """Weighted average trust score of winning candidates."""
        scores = []
        for group in conflict_groups:
            if group.winning_rule and group.candidates:
                winning = next(
                    (c for c in group.candidates if c.rule is group.winning_rule),
                    group.candidates[0],
                )
                scores.append(winning.trust.total_score)
        if not scores:
            return 1.0  # Uncontested rules have implicit full confidence
        return round(sum(scores) / len(scores), 4)

    def _format_rules(self, rules, scope, confidence_score, source_count,
                       conflicts_resolved, source_urls) -> str:
        lines = [
            f"Scope: {scope}",
            f"Confidence score (fixed, copy exactly): {confidence_score}",
            f"Version (fixed, copy exactly): 1",
            f"Source count (fixed, copy exactly): {source_count}",
            f"Conflicts resolved (fixed, copy exactly): {conflicts_resolved}",
            f"Source URLs (fixed, copy exactly): {source_urls}",
            "",
            "Resolved rules to compile:",
        ]
        for i, rule in enumerate(rules, 1):
            lines.append(f"  {i}. {rule.content}")
        return "\n".join(lines)
```

### Pattern 3: Storage Extension for Skills

Extend `store.py` with save/load for Skill, following the identical pattern used for RawMessage and ExtractedRule.

```python
# src/storage/store.py — additions
# Source: follows existing save_messages / save_rules patterns in store.py
from src.models.skill import Skill
import json
from pathlib import Path


def save_skill(skill: Skill, skills_dir: Path) -> Path:
    """Write a Skill to skills/{skill_name}.json.

    Creates the directory if it does not exist.
    Returns the path written to.
    """
    skills_dir.mkdir(parents=True, exist_ok=True)
    out_path = skills_dir / f"{skill.skill_name}.json"
    out_path.write_text(skill.model_dump_json(indent=2), encoding="utf-8")
    return out_path


def load_skill(path: Path) -> Skill:
    """Read a JSON file produced by save_skill() and return a Skill instance."""
    return Skill.model_validate_json(path.read_text(encoding="utf-8"))
```

### Pattern 4: WikiWriter — Pure Python Markdown Generation

No template engine needed at this scale. String formatting is sufficient, explicit, and easy to test.

```python
# src/wiki/writer.py
# Source: project-specific; no external library; follows Markdown conventions
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path

from src.models.skill import Skill


class WikiWriter:
    """Generates and updates Markdown wiki files from Skill instances.

    Satisfies WIKI-01, WIKI-02, WIKI-03.
    Pure Python — no LLM calls, no template engine.
    """

    def __init__(self, wiki_dir: Path) -> None:
        self._wiki_dir = wiki_dir
        self._processes_dir = wiki_dir / "processes"
        self._index_path = wiki_dir / "index.md"
        self._log_path = wiki_dir / "log.md"

    def write_skill_page(self, skill: Skill) -> Path:
        """Write wiki/processes/{skill_name}.md for a skill. WIKI-01."""
        self._processes_dir.mkdir(parents=True, exist_ok=True)
        page_path = self._processes_dir / f"{skill.skill_name}.md"
        page_path.write_text(self._render_skill(skill), encoding="utf-8")
        return page_path

    def update_index(self, skill: Skill) -> None:
        """Append skill to wiki/index.md if not already listed. WIKI-02.

        Idempotent: re-running for the same skill does not duplicate entries.
        """
        self._wiki_dir.mkdir(parents=True, exist_ok=True)
        existing = self._index_path.read_text(encoding="utf-8") if self._index_path.exists() else "# Wiki Index\n"
        entry = f"- [{skill.skill_name}](processes/{skill.skill_name}.md)"
        if entry not in existing:
            updated = existing.rstrip() + f"\n{entry}\n"
            self._index_path.write_text(updated, encoding="utf-8")

    def append_log(self, skill: Skill) -> None:
        """Append a timestamped entry to wiki/log.md. WIKI-03."""
        self._wiki_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(tz=timezone.utc).isoformat()
        entry = (
            f"- {timestamp}: Compiled skill `{skill.skill_name}` "
            f"(v{skill.version}, confidence={skill.confidence_score:.2f}, "
            f"sources={skill.source_count}, conflicts_resolved={skill.conflicts_resolved})\n"
        )
        with self._log_path.open("a", encoding="utf-8") as f:
            f.write(entry)

    def _render_skill(self, skill: Skill) -> str:
        rules_md = "\n".join(f"- {rule}" for rule in skill.decision_rules)
        sources_md = "\n".join(f"- {url}" for url in skill.source_urls)
        return (
            f"# {skill.skill_name.replace('_', ' ').title()}\n\n"
            f"**Version:** {skill.version}  \n"
            f"**Confidence:** {skill.confidence_score:.2f}  \n"
            f"**Sources:** {skill.source_count}  \n"
            f"**Conflicts resolved:** {skill.conflicts_resolved}  \n"
            f"**Scope:** {skill.scope}  \n\n"
            f"## Summary\n\n{skill.summary}\n\n"
            f"## Decision Rules\n\n{rules_md}\n\n"
            f"## Source References\n\n{sources_md}\n"
        )
```

### Pattern 5: compile CLI Subcommand

The `compile` command reads from `output/extracted/` (same directory written by `extract`), runs conflict resolution, compiles resolved groups into skills, and writes wiki output. It must refuse to run if any HUMAN_REQUIRED conflicts exist — same gate as the `conflicts` command.

```python
# src/cli.py — compile subcommand
@app.command()
def compile_skills(
    rules_dir: Path = typer.Option(Path("output/extracted"), "--rules-dir"),
    skills_dir: Path = typer.Option(Path("skills"), "--skills-dir"),
    wiki_dir: Path = typer.Option(Path("wiki"), "--wiki-dir"),
) -> None:
    """Compile resolved rules into Skill JSON files and wiki pages."""
    # 1. Load all extracted rules
    # 2. Run ConflictResolver — if any HUMAN_REQUIRED, abort with clear error
    # 3. Group AUTO_RESOLVED groups by scope into per-skill batches
    # 4. For each batch: call SkillCompiler.compile(); validate (Pydantic catches bad output)
    # 5. save_skill() to skills/{name}.json
    # 6. WikiWriter.write_skill_page(), update_index(), append_log()
    # 7. Print summary with Rich
    pass
```

**IMPORTANT naming note:** Avoid naming the CLI function `compile` — it shadows Python's built-in. Use `compile_skills` as the function name; Typer derives the command name from the function name but you can override with `name="compile"` in the decorator.

### Pattern 6: lint CLI Subcommand

```python
# src/cli.py — lint subcommand
@app.command()
def lint(
    skills_dir: Path = typer.Option(Path("skills"), "--skills-dir"),
) -> None:
    """Validate all files in skills/ against the Skill Pydantic schema."""
    from pydantic import ValidationError
    from rich.table import Table

    skill_files = sorted(skills_dir.glob("*.json")) if skills_dir.exists() else []
    if not skill_files:
        console.print("[yellow]No skill files found to lint.[/yellow]")
        raise typer.Exit(code=0)

    table = Table(show_header=True)
    table.add_column("File")
    table.add_column("Status")
    table.add_column("Error")

    any_failed = False
    for path in skill_files:
        try:
            Skill.model_validate_json(path.read_text(encoding="utf-8"))
            table.add_row(path.name, "[green]PASS[/green]", "")
        except ValidationError as e:
            table.add_row(path.name, "[red]FAIL[/red]", str(e).split("\n")[0])
            any_failed = True

    console.print(table)
    if any_failed:
        raise typer.Exit(code=1)
```

### Pattern 7: query CLI Subcommand

Keyword search across `skills/*.json` and `wiki/**/*.md` content. No indexing, no embeddings — plain substring match on lowercased content.

```python
# src/cli.py — query subcommand
@app.command()
def query(
    text: str = typer.Argument(..., help="Text to search for"),
    skills_dir: Path = typer.Option(Path("skills"), "--skills-dir"),
    wiki_dir: Path = typer.Option(Path("wiki"), "--wiki-dir"),
) -> None:
    """Search skills/ and wiki/ for keyword matches."""
    needle = text.lower()
    found_any = False

    for path in list(skills_dir.glob("*.json")) + list(wiki_dir.rglob("*.md")):
        content = path.read_text(encoding="utf-8")
        if needle in content.lower():
            # Print the first matching line with context
            for line in content.splitlines():
                if needle in line.lower():
                    console.print(f"[bold]{path}[/bold]: {line.strip()}")
                    found_any = True
                    break

    if not found_any:
        console.print(f"[yellow]No matches found for '{text}'[/yellow]")
```

### Pattern 8: Grouping Resolved Rules into Per-Skill Batches

The compile command must group the resolved rules by scope to produce one Skill per topic domain. Rules that share the same `scope` field become one Skill.

```python
# Grouping logic in compile CLI handler or a helper function
from collections import defaultdict

def group_rules_by_scope(
    conflict_groups: list[ConflictGroup],
    all_rules: list[ExtractedRule],
) -> dict[str, tuple[list[ExtractedRule], list[ConflictGroup]]]:
    """Group resolved rules and their conflict groups by scope.

    Returns a dict mapping scope -> (resolved_rules, contributing_groups).
    """
    scope_rules: dict[str, list[ExtractedRule]] = defaultdict(list)
    scope_groups: dict[str, list[ConflictGroup]] = defaultdict(list)

    # Add winning rules from AUTO_RESOLVED groups
    for group in conflict_groups:
        if group.resolution_status == "AUTO_RESOLVED" and group.winning_rule:
            scope_rules[group.winning_rule.scope].append(group.winning_rule)
            scope_groups[group.winning_rule.scope].append(group)

    # Add rules that had no conflicts (not in any ConflictGroup)
    conflicted_rule_ids = {
        id(c.rule)
        for group in conflict_groups
        for c in group.candidates
    }
    for rule in all_rules:
        if id(rule) not in conflicted_rule_ids:
            scope_rules[rule.scope].append(rule)

    return {
        scope: (scope_rules[scope], scope_groups[scope])
        for scope in scope_rules
    }
```

### Pattern 9: Testing Skill Compiler Without Live API

Exact same mock pattern as Phase 2's `make_mock_client`. The only difference is the Pydantic model returned in `parsed_output`.

```python
# tests/test_skill_compiler.py
# Source: mirrors tests/test_extractor.py mock pattern from Phase 2
from unittest.mock import MagicMock
from src.pipeline.skill_compiler import SkillCompiler
from src.models.skill import Skill


def make_mock_compiler_client(skill: Skill) -> MagicMock:
    mock_response = MagicMock()
    mock_response.parsed_output = skill

    mock_client = MagicMock()
    mock_client.messages.parse.return_value = mock_response
    return mock_client
```

### Anti-Patterns to Avoid

- **Naming the CLI function `compile`:** Python built-in. Use `compile_skills` with `@app.command(name="compile")` override, or just accept the Typer-derived command name `compile-skills` and document it. Either is fine; do not shadow the built-in.
- **Running compile when HUMAN_REQUIRED conflicts exist:** The compile command must check for unresolved conflicts before calling the LLM. If any `ConflictGroup.resolution_status == "HUMAN_REQUIRED"`, print the blocking conflicts and exit code 1. Never silently skip HUMAN_REQUIRED groups.
- **Writing Skill JSON without Pydantic validation:** COMP-02 requires visible errors, not silent failures. The `messages.parse()` method raises `ValidationError` on bad output — do not swallow this exception.
- **Using `model_dump()` instead of `model_dump_json()` for serialization:** `model_dump()` returns a Python dict; `model_dump_json()` returns a JSON-serialized string. Use `model_dump_json(indent=2)` for skill files to keep them human-readable and diff-friendly.
- **Overwriting wiki/index.md from scratch on each compile run:** This loses existing entries. Always read-then-append — check whether the skill entry is already in the index before adding it (idempotent).
- **Using `datetime.utcnow()` directly:** `utcnow()` is deprecated in Python 3.12+. Use `datetime.now(tz=timezone.utc)` instead.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| LLM output validation | Manual field checking or `try: json.loads()` | `client.messages.parse(output_format=Skill)` | SDK raises `ValidationError` on schema mismatch; type-safe access via `response.parsed_output` |
| Skill serialization | `json.dumps(skill.dict())` | `skill.model_dump_json(indent=2)` | Pydantic v2 serialization handles types correctly; `indent=2` gives human-readable output |
| Skill deserialization | `json.loads()` + manual field assignment | `Skill.model_validate_json()` | Raises `ValidationError` on bad data — this is the lint command's mechanism |
| Markdown template rendering | Jinja2 or other template engine | f-string composition in `_render_skill()` | One Markdown template per skill page; f-strings are sufficient, zero dependencies |
| File discovery | `os.walk()` or `glob.glob()` | `Path.glob()` / `Path.rglob()` | Pathlib is already the project standard; `rglob("*.md")` handles nested wiki structure |

**Key insight:** The lint command's core mechanism is exactly `Skill.model_validate_json(path.read_text())` in a try/except block. Pydantic v2 raises a rich `ValidationError` with field-level detail — this is the entire lint implementation. There is nothing to build beyond the try/except.

---

## Common Pitfalls

### Pitfall 1: compile Shadows Python Built-in
**What goes wrong:** Defining `def compile(...)` as a Typer command function works but shadows Python's built-in `compile()`. If any test or library calls the built-in, it fails with a `TypeError`.
**Why it happens:** Convenient command name collides with reserved built-in.
**How to avoid:** Name the CLI function `compile_skills` and use `@app.command(name="compile")` to set the CLI-visible name, OR accept the hyphenated Typer default `compile-skills`.
**Warning signs:** `builtins.compile()` calls failing in test or library code.

### Pitfall 2: HUMAN_REQUIRED Conflicts Silently Skipped in compile
**What goes wrong:** The compile command loads rules, runs the resolver, finds HUMAN_REQUIRED groups, and either skips them silently or crashes without explaining why.
**Why it happens:** The resolver returns all groups including HUMAN_REQUIRED; compile must filter these out and gate on them.
**How to avoid:** Check `any(g.resolution_status == "HUMAN_REQUIRED" for g in groups)` before proceeding. If True, print the blocking conflict names using Rich and exit code 1 with message "Run `python -m src.cli conflicts` to review."
**Warning signs:** Skills compiled from incomplete data; provenance gaps in skill files.

### Pitfall 3: Skill name_slug Mismatch with File Path
**What goes wrong:** `skill.skill_name` contains spaces or uppercase, causing `skills/Enterprise Pricing.json` on some filesystems and `skills/enterprise_pricing.json` on others.
**Why it happens:** LLM-generated `skill_name` may not follow the slug convention despite prompt instructions.
**How to avoid:** Add a Pydantic validator on `Skill.skill_name` that enforces lowercase + underscores: `field_validator('skill_name') -> re.sub(r'[^a-z0-9_]', '_', v.lower())`. Then `save_skill()` uses the validated name directly.
**Warning signs:** File paths with spaces; `lint` command failing to glob correctly.

### Pitfall 4: Wiki Index Grows Duplicate Entries on Re-run
**What goes wrong:** Running `compile` twice for the same skill produces two identical lines in `wiki/index.md`.
**Why it happens:** The append-to-index logic checks `if entry not in existing` but uses a stale read of the existing content.
**How to avoid:** The read and write of `index.md` must be in the same function call with a single file read at the start. The `update_index()` method reads, checks, and writes atomically (no interleaving). Test this explicitly with a second call for the same skill.
**Warning signs:** Duplicate entries in wiki/index.md; growing index file size on repeated runs.

### Pitfall 5: ValidationError on Compile Swallowed Without Context
**What goes wrong:** `messages.parse()` raises `ValidationError`, which is caught and re-raised without printing the offending LLM output. The user sees a cryptic Pydantic error with no context.
**Why it happens:** Not logging the LLM response before the exception is raised.
**How to avoid:** Wrap the `messages.parse()` call in a try/except; log the raw response text and the rule context to the console before re-raising. In the CLI handler, catch `ValidationError` and print `[red]LLM output failed Skill schema validation[/red]` with the error detail before exiting code 1.
**Warning signs:** Bare `ValidationError` tracebacks with no rule context.

### Pitfall 6: Model Deprecation (Inherited from Phase 2)
**What goes wrong:** `claude-sonnet-4-20250514` retires June 15, 2026. The new `SkillCompiler` uses the same MODEL constant.
**Why it happens:** The deprecation deadline is real and approaching.
**How to avoid:** The `SkillCompiler` must reuse the same `MODEL` constant as `rule_extractor.py` (or share it from a config module). The existing TODO comment covers both usages. Consider extracting `MODEL` to `src/config.py` so there is one place to update at migration time.
**Warning signs:** HTTP 400 after June 15, 2026.

### Pitfall 7: datetime.utcnow() Deprecation
**What goes wrong:** `datetime.utcnow()` is deprecated in Python 3.12 and will raise a `DeprecationWarning`.
**Why it happens:** Common pattern from older Python docs.
**How to avoid:** Use `datetime.now(tz=timezone.utc)` throughout. Import `timezone` from `datetime` module.
**Warning signs:** `DeprecationWarning: datetime.utcnow()` in test output.

---

## Code Examples

Verified patterns from official sources:

### messages.parse() with Pydantic model (confirmed working for Skill)
```python
# Source: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
# Verified 2026-05-18 — output_format parameter still accepted
from pydantic import BaseModel
from anthropic import Anthropic

client = Anthropic()

class Skill(BaseModel):
    skill_name: str
    summary: str
    # ... other fields

response = client.messages.parse(
    model="claude-sonnet-4-20250514",
    max_tokens=2048,
    temperature=0,
    messages=[{"role": "user", "content": "..."}],
    output_format=Skill,
)

skill: Skill = response.parsed_output
```

### Pydantic field_validator for skill_name slug enforcement
```python
# Source: https://docs.pydantic.dev/latest/concepts/validators/
import re
from pydantic import BaseModel, field_validator

class Skill(BaseModel):
    skill_name: str

    @field_validator("skill_name")
    @classmethod
    def slugify(cls, v: str) -> str:
        """Enforce lowercase underscore format: 'enterprise_pricing'."""
        return re.sub(r"[^a-z0-9_]", "_", v.lower()).strip("_")
```

### Pydantic model_validate_json for lint command
```python
# Source: https://docs.pydantic.dev/latest/concepts/json/
from pydantic import ValidationError
from pathlib import Path

try:
    skill = Skill.model_validate_json(Path("skills/enterprise_pricing.json").read_text())
    # PASS
except ValidationError as e:
    # FAIL — e contains field-level detail
    print(f"Validation failed: {e.error_count()} errors")
    for err in e.errors():
        print(f"  {err['loc']}: {err['msg']}")
```

### Timezone-aware datetime for wiki log entries
```python
# Source: Python 3.12+ docs — utcnow() deprecated, use this pattern
from datetime import datetime, timezone

timestamp = datetime.now(tz=timezone.utc).isoformat()
# Produces: "2026-05-18T14:22:05.123456+00:00"
```

### Rich Table for lint output
```python
# Source: https://rich.readthedocs.io/en/latest/tables.html — follows Phase 2 pattern
from rich.console import Console
from rich.table import Table

console = Console()
table = Table(show_header=True, show_lines=True)
table.add_column("File")
table.add_column("Status")
table.add_column("Error")

table.add_row("enterprise_pricing.json", "[green]PASS[/green]", "")
table.add_row("broken_skill.json", "[red]FAIL[/red]", "summary: field required")
console.print(table)
```

### MagicMock for SkillCompiler tests
```python
# Source: follows Phase 2 make_mock_client pattern in tests/test_extractor.py
from unittest.mock import MagicMock
from src.models.skill import Skill

def make_mock_compiler_client(skill: Skill) -> MagicMock:
    mock_response = MagicMock()
    mock_response.parsed_output = skill

    mock_client = MagicMock()
    mock_client.messages.parse.return_value = mock_response
    return mock_client
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `messages.create()` + `json.loads(response.content[0].text)` | `messages.parse(output_format=MyModel)` | Late 2025 GA | Eliminates JSON parsing fragility; returns typed Pydantic objects |
| `output_format` parameter | `output_config.format` (internal SDK routing) | Late 2025 | `messages.parse()` still accepts `output_format` as convenience alias; no code change required |
| `datetime.utcnow()` | `datetime.now(tz=timezone.utc)` | Python 3.12 | `utcnow()` deprecated; use timezone-aware form |

**Deprecated/outdated:**
- `claude-sonnet-4-20250514`: Deprecated, retirement June 15 2026. Still functional until then. Successor model: `claude-sonnet-4-6`. The existing TODO comment in `rule_extractor.py` covers this; the Skill compiler must carry the same warning.
- `datetime.utcnow()`: DeprecationWarning in Python 3.12+. Use `datetime.now(tz=timezone.utc)`.

---

## Open Questions

1. **Skill grouping strategy: one skill per scope, or one skill per conflict group?**
   - What we know: COMP-01 says "compile a set of resolved ExtractedRules into a structured Skill JSON." WIKI-01 says "per skill." The natural grouping is by `scope` (e.g., "enterprise pricing" → one skill).
   - What's unclear: If two `scope` values are nearly identical ("enterprise pricing" vs. "enterprise plan pricing"), should they merge?
   - Recommendation: Group by exact `scope` string equality. This mirrors the conflict resolution scope guard already in place. Document this as a known limitation — fuzzy scope merging is a Phase 4+ concern.

2. **`version` field management: always write 1, or read-then-increment?**
   - What we know: WIKI-01 requires a `version` field. The Skill model defines `version: int`.
   - What's unclear: If a skill file already exists in `skills/`, should re-running compile increment the version or overwrite at v1?
   - Recommendation: Always start at `version=1`. If an existing file is present, read its version and pass `version=existing.version + 1` to the compiler prompt. This makes re-runs produce versioned output. The lint command should verify `version >= 1`.

3. **How to handle rules with no conflict groups (uncontested rules)?**
   - What we know: Not all ExtractedRules appear in ConflictGroups. The conflict resolver only returns groups with >= 2 rules.
   - What's unclear: Should uncontested rules be compiled into skills?
   - Recommendation: Yes. Collect all rules that are NOT in any ConflictGroup (not in `group.candidates` for any group) and treat each scope's uncontested rules as implicit skill material with `conflicts_resolved=0` and `confidence_score=1.0` (no contradiction = full confidence).

4. **Compile command name conflict with Python built-in**
   - What we know: `compile` is a Python built-in function. Typer generates a function name that becomes a CLI subcommand.
   - What's unclear: Whether Typer decorating a function named `compile` causes actual issues in practice.
   - Recommendation: Name the function `compile_skills` and pass `name="compile"` to `@app.command()`. This is the safe path with zero risk of built-in shadowing.

---

## Sources

### Primary (HIGH confidence)
- `https://platform.claude.com/docs/en/build-with-claude/structured-outputs` — `messages.parse()` method confirmed still accepts `output_format`; `output_config.format` noted as underlying implementation
- `https://platform.claude.com/docs/en/about-claude/models/overview` — `claude-sonnet-4-20250514` confirmed deprecated with June 15, 2026 retirement; `claude-sonnet-4-6` confirmed as successor; verified 2026-05-18
- `https://docs.pydantic.dev/latest/concepts/validators/` — `field_validator` decorator, `@classmethod` requirement, return value semantics
- `https://docs.pydantic.dev/latest/concepts/json/` — `model_validate_json()` raises `ValidationError` on bad input; `model_dump_json()` for serialization
- Project codebase (`src/models/`, `src/pipeline/rule_extractor.py`, `src/storage/store.py`, `src/cli.py`) — established patterns this phase must follow; verified by reading source files directly

### Secondary (MEDIUM confidence)
- `https://rich.readthedocs.io/en/latest/tables.html` — `Table`, `add_column()`, `add_row()` pattern; consistent with Phase 2 implementation already in `src/cli.py`
- Python 3.12 changelog — `datetime.utcnow()` DeprecationWarning; `datetime.now(tz=timezone.utc)` as replacement

### Tertiary (LOW confidence)
- None — all claims in this research are verified against official documentation or the project codebase.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries verified in pyproject.toml; no new dependencies required; all patterns verified against official SDK docs
- Architecture (Skill model design): HIGH — field set derived directly from WIKI-01 requirements and existing model field patterns; no ambiguity
- Architecture (SkillCompiler): HIGH — identical SDK pattern to RuleExtractor (Phase 2 already working); same mock pattern for tests
- Architecture (WikiWriter): HIGH — pure Python string formatting; no library uncertainty
- Architecture (lint/query): HIGH — Pydantic `model_validate_json` + pathlib glob; both well-established patterns in project
- Pitfalls: HIGH — deprecation warning verified from official model page; other pitfalls derived from analysis of requirements and existing code

**Research date:** 2026-05-18
**Valid until:** 2026-06-01 (stable libraries; note model deprecation deadline of 2026-06-15)
