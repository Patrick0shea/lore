---
phase: 01-foundation
plan: "04"
subsystem: cli
tags: [typer, python, cli, multi-command]

# Dependency graph
requires:
  - phase: 01-01
    provides: "Typer CLI scaffold with single ingest command"
provides:
  - "Typer multi-command CLI with ingest as a proper named subcommand via @app.callback(invoke_without_command=True)"
  - "Multi-command structure ready for Phase 2 expansion (conflicts, lint, query subcommands)"
affects:
  - 02-extraction

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "@app.callback(invoke_without_command=True): Forces Typer into multi-command mode when only one command is registered"
    - "ctx.invoked_subcommand guard: Print help when CLI invoked with no subcommand"

key-files:
  created: []
  modified:
    - "src/cli.py"

key-decisions:
  - "Use @app.callback(invoke_without_command=True) to force multi-command mode — this is the canonical Typer pattern; adding name='ingest' to @app.command() alone does not fix the promotion issue"
  - "No changes to ingest() function body — the fix is purely in the app-level callback, not the command itself"

patterns-established:
  - "Multi-command Typer pattern: @app.callback(invoke_without_command=True) + ctx.invoked_subcommand guard must be present before any Phase 2 subcommands are added"

requirements-completed: [INGEST-01]

# Metrics
duration: 2min
completed: 2026-05-17
---

# Phase 1 Plan 04: CLI Multi-Command Fix Summary

**Typer single-command promotion bug fixed by adding @app.callback(invoke_without_command=True), enabling `ingest` as a proper named subcommand and structuring the CLI for Phase 2 expansion**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-05-17T12:46:35Z
- **Completed:** 2026-05-17T12:47:11Z
- **Tasks:** 1
- **Files modified:** 1

## Accomplishments

- `python -m src.cli ingest --source <file>` now exits 0 (was exit 2 with "Got unexpected extra argument (ingest)")
- `python -m src.cli --help` now shows `ingest` under "Commands:" section
- `python -m src.cli ingest --help` exits 0 showing --source/--output/--users options
- All 15 existing pytest tests in tests/test_ingestor.py still pass without modification
- CLI structure prepared for Phase 2 subcommands (conflicts, lint, query)

## Task Commits

Each task was committed atomically:

1. **Task 1: Register ingest as a named Typer subcommand** - `2380617` (fix)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `src/cli.py` - Added `@app.callback(invoke_without_command=True)` and `def main(ctx: typer.Context)` callback to force multi-command mode; ingest function body unchanged

## Decisions Made

- Used `@app.callback(invoke_without_command=True)` rather than any other approach — this is the canonical Typer fix for single-command promotion. Typer promotes a lone `@app.command()` to root level when no callback is present; the callback forces multi-command mode regardless of how many commands are registered.
- Left `@app.command()` on ingest unchanged — function name `ingest` is already used by Typer to derive the subcommand name automatically; `name="ingest"` is not needed.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- CLI is now structured for Phase 2 subcommands: `conflicts`, `lint`, `query` can each be added with a plain `@app.command()` decorator
- Phase 1 foundation complete: RawMessage model, BaseIngestor ABC, SlackIngestor, JSON storage, and CLI all operational
- INGEST-01 requirement fully satisfied: `python -m src.cli ingest --source <file>` exits 0 and writes normalized JSON

---
*Phase: 01-foundation*
*Completed: 2026-05-17*

## Self-Check: PASSED

- FOUND: src/cli.py
- FOUND: .planning/phases/01-foundation/01-04-SUMMARY.md
- FOUND commit: 2380617 (fix(01-04): register ingest as named Typer subcommand)
