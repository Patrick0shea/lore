---
phase: 01-foundation
plan: "01"
subsystem: data-model
tags: [pydantic, typer, rich, python-dotenv, abc, hatchling]

# Dependency graph
requires: []
provides:
  - "RawMessage Pydantic v2 model — normalized message contract for all ingestors"
  - "BaseIngestor ABC — extensibility interface for all source parsers"
  - "save_messages() / load_messages() — all file I/O lives in src/storage/store.py"
  - "Typer CLI scaffold with ingest command wired to SlackIngestor (lazy import)"
  - "pyproject.toml with noledge entry point and all runtime/dev dependencies"
affects:
  - 01-02-PLAN
  - 01-03-PLAN

# Tech tracking
tech-stack:
  added:
    - "pydantic>=2.13.4 (v2, ConfigDict, model_dump_json, model_validate)"
    - "typer>=0.25.1"
    - "rich>=15.0.0"
    - "python-dotenv>=1.2.2"
    - "anthropic>=0.102.0 (declared, used in phase 2)"
    - "hatchling (build backend)"
    - "pytest>=9.0.2, ruff>=0.15.13 (dev)"
  patterns:
    - "ConfigDict(extra='forbid') on all Pydantic models — rejects unknown fields"
    - "ABC with single @abstractmethod ingest() — one method per ingestor type"
    - "Lazy import inside CLI command body — --help works before dependencies exist"
    - "save_messages uses model_dump_json() per message joined into JSON array"
    - "load_messages uses model_validate() for Pydantic v2 deserialization"

key-files:
  created:
    - "src/models/raw_message.py"
    - "src/pipeline/base_ingestor.py"
    - "src/storage/store.py"
    - "src/cli.py"
    - "pyproject.toml"
    - "src/__init__.py"
    - "src/models/__init__.py"
    - "src/pipeline/__init__.py"
    - "src/storage/__init__.py"
    - "output/.gitkeep"
    - ".gitignore"
  modified: []

key-decisions:
  - "author_role typed as str|None (not an Enum) — keeps model flexible for evolving ROLE_MAP without schema migration"
  - "BaseIngestor uses abc.ABC only (no Pydantic BaseModel) — avoids MRO issues confirmed in Pydantic GitHub #11939"
  - "SlackIngestor imported lazily inside ingest() command body — --help works before plan 01-02 exists"
  - "source field defaults to 'slack' on RawMessage — enables multi-source extensibility without required field"
  - "save_messages writes raw JSON array string (not json.dumps) — preserves Pydantic v2 serialization exactly"

patterns-established:
  - "ConfigDict(extra='forbid'): All RawMessage subclasses and future Pydantic models must reject unknown fields"
  - "ABC ingestor pattern: Each new source (Teams, email) implements BaseIngestor.ingest() only — no other changes needed"
  - "Lazy CLI imports: CLI commands that depend on plan-N+1 modules import them inside the function body"

requirements-completed: [INGEST-01, INGEST-05]

# Metrics
duration: 2min
completed: 2026-05-16
---

# Phase 1 Plan 01: Foundation Scaffold Summary

**RawMessage Pydantic v2 model, BaseIngestor ABC, JSON storage I/O, and Typer CLI scaffold with lazy SlackIngestor import**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-05-16T20:21:24Z
- **Completed:** 2026-05-16T20:23:00Z
- **Tasks:** 3
- **Files modified:** 11

## Accomplishments

- Pydantic v2 RawMessage model with `extra='forbid'`, `author_role=str|None`, and `source='slack'` default
- BaseIngestor ABC enforcing `ingest(source: Path) -> list[RawMessage]` at instantiation time
- Storage layer with `save_messages` / `load_messages` round-tripping without data loss
- Typer CLI with `ingest` command that shows full `--help` before `SlackIngestor` exists (lazy import pattern)
- pyproject.toml configured with `noledge = "src.cli:app"` entry point and all dependencies

## Task Commits

Each task was committed atomically:

1. **Task 1: Bootstrap pyproject.toml and src package structure** - `354991e` (chore)
2. **Task 2: RawMessage Pydantic model and BaseIngestor ABC** - `d2395c5` (feat)
3. **Task 3: Storage layer and Typer CLI scaffold** - `0d1c915` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `pyproject.toml` - Package config, entry point `noledge = "src.cli:app"`, all runtime/dev deps
- `src/__init__.py` - Package root
- `src/models/__init__.py` - Models package
- `src/models/raw_message.py` - RawMessage Pydantic v2 model (exports: RawMessage)
- `src/pipeline/__init__.py` - Pipeline package
- `src/pipeline/base_ingestor.py` - BaseIngestor ABC (exports: BaseIngestor)
- `src/storage/__init__.py` - Storage package
- `src/storage/store.py` - File I/O helpers (exports: save_messages, load_messages)
- `src/cli.py` - Typer app with ingest command (exports: app)
- `output/.gitkeep` - Tracks output directory in git
- `.gitignore` - Excludes output/*, .env, .venv, __pycache__, etc.

## Decisions Made

- `author_role` typed as `str | None` rather than Enum — keeps the model flexible for evolving ROLE_MAP without requiring schema migration as roles change
- `BaseIngestor` inherits from `abc.ABC` only, not Pydantic `BaseModel` — mixing the two causes MRO issues (Pydantic GitHub #11939)
- `SlackIngestor` imported lazily inside the `ingest()` command body — `--help` resolves before plan 01-02 is written; no stub or mock needed
- `save_messages` builds the JSON array as a string rather than calling `json.dumps(list)` — preserves Pydantic v2's exact serialization output including datetime handling

## Deviations from Plan

None - plan executed exactly as written.

Additional `.gitignore` was created (not listed in plan's `files_modified`) — this is necessary infrastructure, not a deviation.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Notes for Plan 01-02

- `SlackIngestor` must accept `users: dict` at `__init__` — the CLI passes `load_users(users_path)` output directly
- `ROLE_MAP` should live in `src/pipeline/slack_ingestor.py` — it is Slack-specific and not part of the base contract
- `load_users(path: Path) -> dict` must be importable from `src.pipeline.slack_ingestor` — the CLI imports it at `from src.pipeline.slack_ingestor import SlackIngestor, load_users`
- `BaseIngestor.ingest()` return type is `list[RawMessage]` — `SlackIngestor.ingest()` must match exactly

## Next Phase Readiness

- Plan 01-02 (SlackIngestor) can start immediately — `RawMessage` and `BaseIngestor` contracts are in place
- Plan 01-03 (conflict detection) can start after 01-02 — it depends on having real normalized messages to detect against
- All src/ packages are importable; no build steps required before writing plan 01-02 code

---
*Phase: 01-foundation*
*Completed: 2026-05-16*
