---
phase: 02-extraction-and-conflict-core
plan: 02
subsystem: pipeline
tags: [tdd, llm, extraction, mocking, pydantic, anthropic]

# Dependency graph
requires:
  - phase: 02-extraction-and-conflict-core
    provides: ExtractedRule and ExtractionBatch Pydantic models (src/models/extracted_rule.py)
  - phase: 01-foundation
    provides: RawMessage model, SlackIngestor, sample test fixtures
provides:
  - RuleExtractor class with injected client for testability (src/pipeline/rule_extractor.py)
  - chunk_by_thread() helper with thread integrity guarantee (src/pipeline/rule_extractor.py)
  - TEST-04: extractor test suite with 5 cases using MagicMock Anthropic client
affects: [02-03-PLAN]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Client injection pattern: RuleExtractor(client=...) accepts any duck-typed client, enabling MagicMock in tests without importing anthropic"
    - "thread-first chunking: defaultdict groups by thread_id, then packs into MAX_MESSAGES_PER_CHUNK=20 batches preserving thread integrity"
    - "source_ts provenance validation: drop rules with unrecognised ts, log warning, no raise (Phase 2 tolerance policy)"

key-files:
  created:
    - src/pipeline/rule_extractor.py
    - tests/test_extractor.py
  modified:
    - tests/conftest.py

key-decisions:
  - "Client injection over module-level anthropic import — tests pass MagicMock directly, no live API key needed"
  - "source_ts validation drops hallucinated rules silently (warning log only) — Phase 2 tolerance policy from research"
  - "MODEL constant has TODO deprecation comment — migrate to claude-sonnet-4-6 before 2026-06-15"

patterns-established:
  - "RuleExtractor.extract() for single-chunk direct control (tests); extract_all() for production chunked usage"
  - "make_mock_client() test helper pattern: MagicMock wrapping ExtractionBatch for predictable structured output"

requirements-completed: [EXTR-01, EXTR-02, EXTR-03, TEST-04]

# Metrics
duration: 3min
completed: 2026-05-17
---

# Phase 2 Plan 2: RuleExtractor Summary

**RuleExtractor class with MagicMock-compatible client injection, thread-first chunking (MAX=20), and source_ts provenance validation — 5 TDD tests pass without any live Anthropic API calls**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-05-17T19:58:45Z
- **Completed:** 2026-05-17T20:01:31Z
- **Tasks:** 2 (TDD: RED then GREEN)
- **Files modified:** 3 (2 created, 1 extended)

## Accomplishments
- Wrote 5 failing tests (RED) covering: rule extraction with mock, empty return for noise, source_ts hallucination drop, thread grouping, chunk size limit
- Implemented RuleExtractor with client injection pattern — no anthropic import in tests, MagicMock passed directly
- chunk_by_thread() groups by thread_id then packs into <=20 message chunks without splitting threads
- source_ts validation drops rules with unrecognised timestamps (warning log, no raise) per Phase 2 tolerance policy
- extract_all() production entry-point handles chunking automatically; extract() used directly in tests
- All 15 Phase 1 (test_ingestor.py) tests still pass — zero regressions

## Task Commits

Each task was committed atomically:

1. **Task 1: RED - Write failing tests for RuleExtractor** - `c8dfd22` (test)
2. **Task 2: GREEN - Implement RuleExtractor to pass all tests** - `58b76ca` (feat)

## Files Created/Modified
- `src/pipeline/rule_extractor.py` - RuleExtractor class, chunk_by_thread(), MODEL constant, SYSTEM_PROMPT, _format_messages()
- `tests/test_extractor.py` - 5 test cases in TestRuleExtractor and TestChunkByThread classes
- `tests/conftest.py` - Added sample_slack_messages session fixture using SlackIngestor

## Decisions Made
- Client injection over module-level anthropic import: RuleExtractor(client=mock) keeps tests free of live API deps
- source_ts validation uses warning-only drop (no raise) — tolerance policy avoids crashing pipeline on imperfect LLM output
- MODEL constant "claude-sonnet-4-20250514" has TODO deprecation comment to migrate to claude-sonnet-4-6 by 2026-06-15
- extract() vs extract_all() split: direct control for tests, chunked production path kept separate

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required. All tests use MagicMock.

## Next Phase Readiness
- RuleExtractor ready for use in 02-03 conflict detection pipeline
- chunk_by_thread() exported and tested — 02-03 can use extract_all() for production ingestion
- ExtractionBatch and ExtractedRule integration proven via mock pattern
- 20 tests total now passing (15 Phase 1 + 5 Phase 2)

---
*Phase: 02-extraction-and-conflict-core*
*Completed: 2026-05-17*
