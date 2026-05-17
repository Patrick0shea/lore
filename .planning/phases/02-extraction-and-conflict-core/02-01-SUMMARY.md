---
phase: 02-extraction-and-conflict-core
plan: 01
subsystem: database
tags: [pydantic, models, data-contracts, storage, conflict-detection, role-config]

# Dependency graph
requires:
  - phase: 01-foundation
    provides: RawMessage model and store.py pattern for save_messages/load_messages
provides:
  - ExtractedRule and ExtractionBatch Pydantic models (src/models/extracted_rule.py)
  - TrustBreakdown, ConflictCandidate, ConflictGroup Pydantic models (src/models/conflict.py)
  - RoleConfig and load_role_config() loader (src/conflict/role_config.py)
  - save_rules() and load_rules() storage functions (src/storage/store.py)
affects: [02-02-PLAN, 02-03-PLAN]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Pydantic models with ConfigDict(extra='forbid') for strict field validation"
    - "Source provenance via source_ts field linking rules to originating Slack message timestamps"
    - "Scope field on ExtractedRule prevents phantom conflicts from same-keyword different-scope grouping"
    - "Resolution status as Literal type with TRUST_THRESHOLD constant deferred to resolver module"
    - "Storage pattern: JSON array via model_dump_json() / model_validate() — mirrors save_messages/load_messages"

key-files:
  created:
    - src/models/extracted_rule.py
    - src/models/conflict.py
    - src/conflict/__init__.py
    - src/conflict/role_config.py
  modified:
    - src/storage/store.py

key-decisions:
  - "TRUST_THRESHOLD constant deferred to src/conflict/resolver.py (plan 02-03) — belongs with logic, not data contracts"
  - "ExtractedRule.author_role typed str|None (not Enum) — consistent with RawMessage pattern, flexible for evolving ROLE_MAP"
  - "save_rules() builds JSON array via join of model_dump_json() — exact same pattern as save_messages() for consistency"

patterns-established:
  - "ExtractedRule.source_ts: str — Slack ts provenance link as string, not float, preserves precision"
  - "ConflictGroup.winning_rule: ExtractedRule | None — None when HUMAN_REQUIRED, populated only on AUTO_RESOLVED"
  - "load_role_config() raises ValidationError on malformed input — no silent fallback"

requirements-completed: [EXTR-03, EXTR-04, CONFL-01, CONFL-02, CONFL-04, CONFL-05]

# Metrics
duration: 2min
completed: 2026-05-17
---

# Phase 2 Plan 1: Data Contracts Summary

**Pydantic data contracts for Phase 2 extraction and conflict detection: ExtractedRule (8 fields with source_ts provenance), ConflictGroup with Literal resolution_status, RoleConfig loader, and save_rules/load_rules storage extension**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-05-17T13:34:59Z
- **Completed:** 2026-05-17T13:36:30Z
- **Tasks:** 2
- **Files modified:** 5 (4 created, 1 extended)

## Accomplishments
- Created ExtractedRule (8 fields: content, keywords, scope, source_ts, author_id, author_role, channel, timestamp) and ExtractionBatch models with extra="forbid" validation
- Created TrustBreakdown, ConflictCandidate, ConflictGroup models with Literal["AUTO_RESOLVED", "HUMAN_REQUIRED"] resolution_status
- Implemented RoleConfig Pydantic model and load_role_config() loader for Slack user ID → role weight JSON files
- Extended store.py with save_rules() and load_rules() following the identical pattern as save_messages/load_messages
- All 15 Phase 1 tests still pass — zero regressions

## Task Commits

Each task was committed atomically:

1. **Task 1: Create ExtractedRule, ExtractionBatch, and conflict Pydantic models** - `35376f7` (feat)
2. **Task 2: Implement RoleConfig loader and extend storage for ExtractedRule** - `56853ea` (feat)

## Files Created/Modified
- `src/models/extracted_rule.py` - ExtractedRule and ExtractionBatch Pydantic models
- `src/models/conflict.py` - TrustBreakdown, ConflictCandidate, ConflictGroup models
- `src/conflict/__init__.py` - New conflict package initializer (empty)
- `src/conflict/role_config.py` - RoleConfig model and load_role_config() loader
- `src/storage/store.py` - Extended with save_rules() and load_rules() functions

## Decisions Made
- TRUST_THRESHOLD constant NOT added here — deferred to src/conflict/resolver.py (plan 02-03) where it belongs with resolution logic
- ExtractedRule.author_role typed str|None (not Enum) — matches RawMessage.author_role pattern, keeps model flexible
- source_ts stored as str (not float) to preserve Slack's full timestamp precision (e.g., "1700000001.000100")

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- All types locked: plans 02-02 and 02-03 can import from these modules without redefining them
- ConflictGroup.resolution_status and winning_rule fields ready for resolver implementation (02-03)
- RoleConfig.load_role_config() ready for use in trust scoring pipeline (02-02)
- save_rules()/load_rules() ready for extraction pipeline output (02-02)

---
*Phase: 02-extraction-and-conflict-core*
*Completed: 2026-05-17*
