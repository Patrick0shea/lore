---
phase: 02-extraction-and-conflict-core
plan: 03
subsystem: conflict-detection
tags: [conflict, trust-scoring, cli, rich, pure-python, tdd]

# Dependency graph
requires:
  - phase: 02-extraction-and-conflict-core
    provides: ExtractedRule, ConflictGroup, TrustBreakdown, ConflictCandidate Pydantic models (02-01)
  - phase: 02-extraction-and-conflict-core
    provides: RuleExtractor with extract_all() production entry-point (02-02)
  - phase: 01-foundation
    provides: save_messages/load_messages storage pattern, CLI Typer app skeleton
provides:
  - ConflictResolver class with resolve() returning list[ConflictGroup] (src/conflict/resolver.py)
  - compute_trust() and group_by_keyword() module-level functions (src/conflict/resolver.py)
  - TRUST_THRESHOLD=0.75 and ROLE_WEIGHTS dict (src/conflict/resolver.py)
  - extract CLI subcommand: ingest->extract pipeline step (src/cli.py)
  - conflicts CLI subcommand: Rich Table conflict report with exit code 1 on HUMAN_REQUIRED (src/cli.py)
  - TEST-05: 8-case resolver test suite (tests/test_conflict_resolver.py)
affects: []

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Pure-Python trust scoring: (recency x 0.4) + (role_weight x 0.4) + (corroboration x 0.2), all components in [0.0, 1.0]"
    - "Scope equality guard in group_by_keyword() prevents phantom conflicts from same-keyword different-scope rules"
    - "SINGLETON_CORROBORATION=1.0 convention: single-rule groups get full corroboration (no contradiction != no support)"
    - "Role weight resolved by prefix match on author_role string; role_overrides dict by author_id takes precedence"
    - "Lazy imports inside CLI command functions: consistent with ingest subcommand, --help works without live deps"
    - "Rich Panel wrapping Rich Table for conflict group display with per-column color coding"

key-files:
  created:
    - src/conflict/resolver.py
    - tests/test_conflict_resolver.py
  modified:
    - src/cli.py

key-decisions:
  - "SINGLETON_CORROBORATION=1.0: a rule with no peers has full corroboration (no contradiction is not lack of support)"
  - "group_by_keyword() uses greedy single-pass assignment: rule_a forms group with all compatible rule_b's found after it — sufficient for current scale"
  - "conflicts CLI exits code 0 when no rules dir exists (graceful, not error) — no extracted data is a valid state"
  - "conflicts CLI exits code 1 only when at least one HUMAN_REQUIRED conflict found — AUTO_RESOLVED only run exits 0"

requirements-completed: [CONFL-01, CONFL-02, CONFL-03, CONFL-04, CONFL-05, CLI-02, TEST-05]

# Metrics
duration: 3min
completed: 2026-05-17
---

# Phase 2 Plan 3: ConflictResolver and CLI Pipeline Summary

**ConflictResolver with pure-Python trust scoring (recency/role/corroboration weighted formula), extract and conflicts CLI subcommands completing the ingest->extract->conflicts pipeline, and 8-case TDD test suite all green**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-05-17T20:05:14Z
- **Completed:** 2026-05-17T20:08:20Z
- **Tasks:** 3 (Task 1, Task 2a, Task 2b)
- **Files modified:** 3 (2 created, 1 extended)

## Accomplishments

- Implemented ConflictResolver with resolve() returning list[ConflictGroup]; groups by keyword intersection AND scope equality (no phantom conflicts)
- Trust formula: (recency x 0.4) + (role_weight x 0.4) + (corroboration x 0.2) — all inputs normalised to [0.0, 1.0]
- ROLE_WEIGHTS dict: founder=1.0, head_of=0.8, manager=0.6, lead=0.5, default=0.3; role_overrides by user ID takes precedence
- TRUST_THRESHOLD=0.75 produces AUTO_RESOLVED when top candidate exceeds it; otherwise HUMAN_REQUIRED
- Wrote 8 test cases (3 detection, 5 scoring) — all pass without any LLM or mock dependencies
- Added extract CLI subcommand: loads RawMessage files, calls RuleExtractor.extract_all(), writes ExtractedRule JSON via save_rules()
- Added conflicts CLI subcommand: Rich Table with Recency/Role/Corroboration/Score columns; exits code 1 on HUMAN_REQUIRED
- Full user pipeline now complete: `noledge ingest` -> `noledge extract` -> `noledge conflicts`
- All 28 tests pass (15 Phase 1 + 5 Phase 2 extractor + 8 Phase 2 resolver)

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement ConflictResolver with trust scoring and keyword grouping** - `965011a` (feat)
2. **Task 2a: Write resolver test suite** - `f6b8834` (test)
3. **Task 2b: Add extract and conflicts CLI subcommands** - `b799d3e` (feat)

## Files Created/Modified

- `src/conflict/resolver.py` - ConflictResolver, compute_trust(), group_by_keyword(), TRUST_THRESHOLD, ROLE_WEIGHTS (176 lines)
- `tests/test_conflict_resolver.py` - 8 test cases in TestConflictDetection and TestTrustScoring classes
- `src/cli.py` - Extended with extract (ingest->extract pipeline) and conflicts (Rich Table + exit code 1) subcommands

## Decisions Made

- SINGLETON_CORROBORATION=1.0: no peers means no contradiction, which we treat as full corroboration support
- group_by_keyword() greedy single-pass: rule_a sweeps forward through rules collecting compatible rule_b's; adequate for current scale, revisit with graph-based approach if rule count exceeds thousands
- conflicts exits 0 when no rules directory found (graceful) — user may not have run extract yet, which is a valid state
- conflicts exits 1 only on HUMAN_REQUIRED to enable CI/CD pipeline gating

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - ConflictResolver is pure Python. The `extract` subcommand requires ANTHROPIC_API_KEY when run against real data, but the resolver and CLI can be tested without it.

## Phase Completion

Phase 02-extraction-and-conflict-core is now complete:
- 02-01: Data contracts (ExtractedRule, ConflictGroup, TrustBreakdown, RoleConfig, store functions)
- 02-02: RuleExtractor with thread-first chunking and MagicMock TDD
- 02-03: ConflictResolver, trust scoring, extract/conflicts CLI, resolver test suite

All CONFL-* requirements delivered. Full pipeline operational.

---
*Phase: 02-extraction-and-conflict-core*
*Completed: 2026-05-17*

## Self-Check: PASSED

- src/conflict/resolver.py: FOUND
- tests/test_conflict_resolver.py: FOUND
- 02-03-SUMMARY.md: FOUND
- Commit 965011a (Task 1): FOUND
- Commit f6b8834 (Task 2a): FOUND
- Commit b799d3e (Task 2b): FOUND
