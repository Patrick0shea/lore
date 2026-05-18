---
phase: 01-foundation
plan: "02"
subsystem: pipeline
tags: [slack, ingestor, tdd, pydantic, json, filtering, thread-detection, role-assignment]

# Dependency graph
requires:
  - phase: 01-01
    provides: "RawMessage Pydantic v2 model, BaseIngestor ABC"
  - phase: 01-03
    provides: "tests/fixtures/sample_slack.json, tests/fixtures/users.json, tests/conftest.py fixtures"
provides:
  - "SlackIngestor(BaseIngestor) concrete implementation — three-part bot/system filter, thread detection, role assignment"
  - "load_users(path: Path) -> dict[str, dict] — reads users.json, returns {} with warning if missing"
  - "ROLE_MAP module-level dict — alice=head_of_support, bob=founder"
  - "tests/test_ingestor.py — 15 pytest tests covering INGEST-02/03/04 behaviors"
affects:
  - 02-extraction

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Three-part noise filter: bot_id OR (filtered subtype) OR no user — any one condition excludes"
    - "thread_broadcast exception: subtype filter skips thread_broadcast (human reply reposted to channel)"
    - "display_name fallback chain: profile.display_name -> profile.name -> user_id"
    - "TDD RED-GREEN-REFACTOR: tests written first, ImportError confirmed, then implementation"

key-files:
  created:
    - "src/pipeline/slack_ingestor.py"
    - "tests/test_ingestor.py"
  modified: []

key-decisions:
  - "channel name = source.parent.name — in production (real Slack export) this is the channel directory name; in tests, parent is 'fixtures'. Tests assert channel is a non-empty string, not a specific value."
  - "ROLE_MAP lives in slack_ingestor.py, not base_ingestor.py — Slack-specific; future ingestors define their own role maps"
  - "load_users() returns {} (not raises) on missing file — CLI still runs with user_id as fallback author_name"
  - "SlackIngestor.__init__ accepts pre-loaded users dict — decouples file I/O from parsing logic, enables testing without disk I/O"

patterns-established:
  - "Noise filter as private method: _is_noise() encapsulates all exclusion logic — easy to extend with new filter rules"
  - "Normalize as private method: _normalize() handles all field mapping — single place to change field derivation"

requirements-completed: [INGEST-02, INGEST-03, INGEST-04]

# Metrics
duration: 2min
completed: 2026-05-17
---

# Phase 1 Plan 02: SlackIngestor Summary

**SlackIngestor with three-part bot/system filter, thread_ts-based reply detection, and ROLE_MAP assignment — 15 TDD tests passing, 16/20 fixture messages ingested correctly**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-05-17T12:31:57Z
- **Completed:** 2026-05-17T12:33:31Z
- **Tasks:** 3
- **Files modified:** 2

## Accomplishments

- SlackIngestor implementing BaseIngestor with `_is_noise()` three-part filter: bot_id, non-thread_broadcast subtype, missing user field
- thread_broadcast messages preserved in output — human replies reposted to channel, distinguished from bot_message and channel_join
- Thread detection via thread_ts != ts; thread_id = thread_ts; 3 replies correctly identified in fixture
- Role assignment via ROLE_MAP: alice=head_of_support, bob=founder, carol=None (not in map)
- load_users() safe against missing file: returns {} with rich warning, CLI continues with user_id fallback
- 15 pytest tests all passing; CLI smoke test: 16 messages from 20-message fixture (4 excluded: 2 bot_id, 2 filtered subtypes)

## SlackIngestor API Surface

```python
# Constructor
SlackIngestor(users: dict[str, dict]) -> None
# users = output of load_users() or {}

# Primary method
ingestor.ingest(source: Path) -> list[RawMessage]
# source = path to Slack channel JSON file
# channel = source.parent.name (directory name in real export)

# Module-level exports
ROLE_MAP: dict[str, str]  # {"alice": "head_of_support", "bob": "founder"}
load_users(path: Path) -> dict[str, dict]  # {user_id: user_obj}; {} if missing
```

## Task Commits

Each task was committed atomically:

1. **Task 1: RED — write failing tests for SlackIngestor** - `72def6e` (test)
2. **Task 2: GREEN — implement SlackIngestor to pass all tests** - `d6e3102` (feat)
3. **Task 3: REFACTOR + end-to-end CLI smoke test** — no code changes (implementation already clean); smoke test passed, no commit needed

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `src/pipeline/slack_ingestor.py` - SlackIngestor class + load_users() + ROLE_MAP (116 lines)
- `tests/test_ingestor.py` - 15 pytest tests across 5 classes (132 lines)

## Decisions Made

- **channel = source.parent.name:** In a real Slack export, channel files live in `{export}/channel-name/YYYY-MM-DD.json` — parent.name gives the channel. In the test fixture path `tests/fixtures/sample_slack.json`, parent.name is "fixtures". Tests assert `msg.channel` is a non-empty string only; channel-specific assertions left for integration tests against real exports.
- **ROLE_MAP in slack_ingestor.py:** Slack-specific concept. Future ingestors (Teams, email) define their own maps or no map at all — keeping it out of BaseIngestor avoids false coupling.
- **load_users() returns {}:** CLI should not crash if users.json is missing. Downstream messages will have user_id as author_name and None as author_role. Logged as a warning via rich Console(stderr=True).
- **Users dict injected at __init__:** Separates file I/O from parsing. Tests pass pre-loaded fixtures directly; CLI calls load_users() before instantiating — clean separation of concerns.

## Channel Name Resolution Note

`source.parent.name` is the correct pattern for real Slack exports where directory structure is:
```
export/
  general/
    2024-01-15.json   <- source.parent.name = "general" (correct)
```

In tests, fixture path is `tests/fixtures/sample_slack.json` and `source.parent.name = "fixtures"`. This is expected and documented. Tests verify channel field is non-empty string, not a specific value.

## Requirements Satisfied

- **INGEST-02:** Thread replies included in output — is_reply=True when thread_ts != ts. 3 replies detected in fixture (2 thread replies + 1 thread_broadcast).
- **INGEST-03:** Bot filtering — bot_id messages excluded; system subtypes (channel_join, channel_leave) excluded; thread_broadcast preserved as exception.
- **INGEST-04:** Role assignment — ROLE_MAP maps alice/bob to named roles; unmapped users (carol) get author_role=None.
- **INGEST-05:** SlackIngestor inherits from BaseIngestor — issubclass(SlackIngestor, BaseIngestor) is True (established in 01-01).

## End-to-End CLI Smoke Test Results

```
$ python -m src.cli --source tests/fixtures/sample_slack.json \
    --users tests/fixtures/users.json \
    --output /tmp/noledge-test-output

Ingested 16 messages → /tmp/noledge-test-output/sample_slack.json
```

Output validation:
- 16 messages (20 raw - 2 bot_id - 2 filtered subtypes)
- Roles seen: {head_of_support, founder, None}
- Replies: 3
- All RawMessage.model_validate() calls succeed

Note: CLI entry point is `python -m src.cli` (ingest is the default/only command, not a subcommand).

## Deviations from Plan

None — plan executed exactly as written.

The plan's CLI example used `python -m src.cli ingest ...` but the actual CLI uses `python -m src.cli ...` (ingest is the default command, not a named subcommand). This was discovered during Task 3 and corrected immediately. Not a code change — just an invocation syntax difference documented here.

## Issues Encountered

Minor: CLI invocation in plan used `ingest` as a subcommand argument, but src/cli.py registers ingest as the default Typer command. Corrected by removing the subcommand argument. No code changes required.

## User Setup Required

None — no external service configuration required.

## Phase 1 Completion Status

All three Phase 1 plans are now complete:
- 01-01 (Foundation scaffold): RawMessage, BaseIngestor, CLI, storage — DONE
- 01-02 (SlackIngestor): Parsing logic with TDD — DONE
- 01-03 (Test fixtures): sample_slack.json, users.json, conftest.py — DONE

Phase 1 is complete. Phase 2 (extraction) can begin immediately. Key handoff notes:
- `load_users()` and `SlackIngestor` are the entry points for the CLI
- Fixture contains two extractable conflicts: pricing ($500 vs $450), refund policy (30-day vs 60-day for annual), and a bonus trial period conflict (14 vs 30 days) at ts 1700000081/1700000082
- All src/ packages are importable; `python -m pytest tests/` passes with 15 tests

---
*Phase: 01-foundation*
*Completed: 2026-05-17*

## Self-Check: PASSED

- src/pipeline/slack_ingestor.py: FOUND
- tests/test_ingestor.py: FOUND
- .planning/phases/01-foundation/01-02-SUMMARY.md: FOUND
- 72def6e (test RED commit): FOUND
- d6e3102 (feat GREEN commit): FOUND
