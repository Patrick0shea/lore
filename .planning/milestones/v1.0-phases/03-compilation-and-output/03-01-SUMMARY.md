---
phase: 03-compilation-and-output
plan: 01
subsystem: pipeline
tags: [pydantic, anthropic, skill-compiler, structured-output, storage]

requires:
  - phase: 02-extraction-and-conflict-core
    provides: ExtractedRule, ConflictGroup, TrustBreakdown models and conflict resolution patterns

provides:
  - Skill Pydantic model (src/models/skill.py) with slug validator and extra=forbid
  - SkillCompiler class (src/pipeline/skill_compiler.py) using messages.parse(output_format=Skill)
  - save_skill() and load_skill() in src/storage/store.py
  - SkillCompiler test suite (tests/test_skill_compiler.py) — 6 tests, no live API key

affects:
  - 03-02 (WikiWriter and compile CLI subcommand depend on Skill model and save_skill/load_skill)
  - 03-03 (lint and query CLI subcommands import Skill for model_validate_json)

tech-stack:
  added: []
  patterns:
    - "SkillCompiler mirrors RuleExtractor: client injection in __init__, messages.parse(output_format=Model)"
    - "Skill slug validator: re.sub(r'[^a-z0-9_]', '_', v.lower()).strip('_') via @field_validator"
    - "save_skill/load_skill follows save_rules/load_rules pattern: model_dump_json(indent=2) / model_validate_json()"
    - "ValidationError from messages.parse() intentionally not caught in compiler — propagates to CLI caller"
    - "_get_next_version reads existing skill file for version increment; falls back to 1 for new skills"

key-files:
  created:
    - src/models/skill.py
    - src/pipeline/skill_compiler.py
    - tests/test_skill_compiler.py
  modified:
    - src/storage/store.py

key-decisions:
  - "SkillCompiler._get_next_version uses lazy import of load_skill inside try/except — avoids circular import risk and gracefully falls back to version=1 on any read error"
  - "confidence_score = mean of winning candidates' trust.total_score in AUTO_RESOLVED groups; 1.0 when no groups (uncontested rules have implicit full confidence)"
  - "ValidationError not caught in SkillCompiler.compile() — COMP-02 requires visible errors; CLI caller must catch and display context before re-raising"
  - "MODEL constant duplicated in skill_compiler.py (not shared with rule_extractor.py) — single-file scope is clearer; TODO deprecation comment maintained"

patterns-established:
  - "Pattern: Skill slug validator on skill_name enforces lowercase_underscore format before saving"
  - "Pattern: MagicMock client with mock_response.parsed_output = Skill instance for compiler tests"

requirements-completed: [COMP-01, COMP-02, COMP-03]

duration: 2min
completed: 2026-05-18
---

# Phase 3 Plan 01: Skill Model, SkillCompiler, and Storage Summary

**9-field Skill Pydantic model with slug validator, SkillCompiler via messages.parse(output_format=Skill), and save_skill/load_skill extending store.py — 6-test suite passes without live API key**

## Performance

- **Duration:** 2 min
- **Started:** 2026-05-18T00:00:17Z
- **Completed:** 2026-05-18T00:02:41Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Skill Pydantic model with all 9 WIKI-01-required fields, extra=forbid, and slug validator enforcing lowercase_underscores
- SkillCompiler class mirrors RuleExtractor pattern exactly: client injection, messages.parse(output_format=Skill), ValidationError propagates
- save_skill/load_skill added to store.py following the established save_rules/load_rules pattern
- 6-test SkillCompiler suite: compile return type, parse call count, confidence scoring, source_urls, conflict count, and save/load roundtrip

## Task Commits

Each task was committed atomically:

1. **Task 1: Skill Pydantic model and SkillCompiler** - `35fe175` (feat)
2. **Task 2: store.py extensions and SkillCompiler test suite** - `9e0b601` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `src/models/skill.py` - Skill Pydantic model with 9 fields, ConfigDict(extra="forbid"), @field_validator slug normalizer
- `src/pipeline/skill_compiler.py` - SkillCompiler class, COMPILE_SYSTEM_PROMPT, confidence/version/prompt helpers
- `src/storage/store.py` - Extended with save_skill() and load_skill() following established store patterns
- `tests/test_skill_compiler.py` - 6-test suite using MagicMock; covers all required test cases from plan

## Decisions Made

- `SkillCompiler._get_next_version` uses a lazy `from src.storage.store import load_skill` inside try/except — avoids circular import and gracefully falls back to version=1 if any read error occurs
- `confidence_score` = mean of `trust.total_score` for winning candidates in AUTO_RESOLVED groups; returns 1.0 when no conflict groups (uncontested rules carry implicit full confidence)
- `ValidationError` intentionally not caught in `SkillCompiler.compile()` — COMP-02 requires the error to be visible; the CLI caller in plan 03-02 will catch and display context
- MODEL constant duplicated in skill_compiler.py rather than shared — single-file scope is clearer at current scale; TODO deprecation comment maintained on both

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Skill data contract fully defined — WikiWriter (plan 03-02) can import Skill directly
- save_skill/load_skill ready for the compile CLI subcommand to use
- SkillCompiler ready to be wired into the compile command in plan 03-02
- Lint command (plan 03-03) can use Skill.model_validate_json() which is already tested via the roundtrip test

## Self-Check: PASSED

- FOUND: src/models/skill.py
- FOUND: src/pipeline/skill_compiler.py
- FOUND: src/storage/store.py (modified)
- FOUND: tests/test_skill_compiler.py
- FOUND: 03-01-SUMMARY.md
- FOUND: commit 35fe175 (feat: Skill model and SkillCompiler)
- FOUND: commit 9e0b601 (feat: store extensions and test suite)

---
*Phase: 03-compilation-and-output*
*Completed: 2026-05-18*
