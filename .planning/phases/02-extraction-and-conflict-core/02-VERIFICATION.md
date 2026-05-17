---
phase: 02-extraction-and-conflict-core
verified: 2026-05-17T21:30:00Z
status: passed
score: 13/13 must-haves verified
human_verification:
  - test: "Run full end-to-end pipeline on a real Slack export with ANTHROPIC_API_KEY set"
    expected: "noledge ingest -> noledge extract -> noledge conflicts produces a visible Rich Table showing trust score breakdowns and flags any HUMAN_REQUIRED conflicts"
    why_human: "extract subcommand calls live Anthropic API; cannot verify structured LLM output without a real API key and real data"
---

# Phase 2: Extraction and Conflict Core Verification Report

**Phase Goal:** The system surfaces contradictory rules buried in Slack history — showing users "you have 3 different refund policies, here they are" with trust score breakdowns and a human review checkpoint
**Verified:** 2026-05-17T21:30:00Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | ExtractedRule has source_ts field linking every rule to its originating message timestamp | VERIFIED | `src/models/extracted_rule.py` line 11: `source_ts: str # Slack ts of the originating message — provenance link (EXTR-03)` |
| 2 | ExtractedRule has scope field preventing phantom conflicts from same-keyword different-scope grouping | VERIFIED | `src/models/extracted_rule.py` line 10: `scope: str`; `group_by_keyword()` in resolver enforces `rule_a.scope == rule_b.scope` guard |
| 3 | ConflictGroup has resolution_status as Literal["AUTO_RESOLVED", "HUMAN_REQUIRED"] and TRUST_THRESHOLD = 0.75 | VERIFIED | `src/models/conflict.py` line 29; `src/conflict/resolver.py` line 17: `TRUST_THRESHOLD = 0.75` |
| 4 | TrustBreakdown exposes recency_component, role_component, corroboration_component separately | VERIFIED | `src/models/conflict.py` lines 11-13; displayed in CLI conflicts Rich Table columns |
| 5 | RoleConfig loads and validates a JSON file mapping Slack user IDs to explicit role weights | VERIFIED | `src/conflict/role_config.py`: `RoleConfig(BaseModel)` with `role_weights: dict[str, float]`; `load_role_config()` uses `model_validate_json()` |
| 6 | store.py exposes save_rules() and load_rules() following the same pattern as save_messages/load_messages | VERIFIED | `src/storage/store.py` lines 26-40: identical JSON array serialization pattern; `ExtractedRule.model_validate` on load |
| 7 | RuleExtractor.extract() calls client.messages.parse() with ExtractionBatch as output_format and returns list[ExtractedRule] | VERIFIED | `src/pipeline/rule_extractor.py` lines 93-102: `output_format=ExtractionBatch`; returns `response.parsed_output.rules` after source_ts validation |
| 8 | chunk_by_thread() keeps all messages with the same thread_id together in the same chunk | VERIFIED | `src/pipeline/rule_extractor.py` lines 49-71: `defaultdict` groups by `thread_id`; test `test_keeps_thread_replies_with_parent` PASSES |
| 9 | ConflictResolver groups rules by keyword intersection AND scope equality (no phantom conflicts) | VERIFIED | `src/conflict/resolver.py` line 120: `if kws_a & kws_b and rule_a.scope == rule_b.scope`; test `test_no_phantom_conflict_different_scope` PASSES |
| 10 | Trust score = (recency × 0.4) + (role_weight × 0.4) + (corroboration × 0.2); all components normalised to [0.0, 1.0] | VERIFIED | `src/conflict/resolver.py` lines 85-88: `recency * 0.4`, `role * 0.4`, `corroboration * 0.2`; test `test_trust_score_in_valid_range` PASSES |
| 11 | Conflicts with max trust score > 0.75 resolve as AUTO_RESOLVED; others as HUMAN_REQUIRED | VERIFIED | `src/conflict/resolver.py` line 157: `if top_score > TRUST_THRESHOLD`; `test_auto_resolves_when_top_score_exceeds_threshold` PASSES |
| 12 | CLI conflicts command prints Rich Table with recency, role, corroboration columns per candidate rule | VERIFIED | `src/cli.py` lines 173-179: `table.add_column("Recency")`, `table.add_column("Role")`, `table.add_column("Corroboration")`, `table.add_column("Score")` |
| 13 | CLI conflicts command prints HUMAN_REQUIRED conflicts and exits with code 1 if any exist | VERIFIED | `src/cli.py` lines 195-203: sets `has_human_required = True` and `raise typer.Exit(code=1)` |

**Score:** 13/13 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/models/extracted_rule.py` | ExtractedRule (8 fields incl. source_ts, scope) and ExtractionBatch | VERIFIED | 22 lines; both classes present with `extra="forbid"`; all 8 fields confirmed |
| `src/models/conflict.py` | TrustBreakdown, ConflictCandidate, ConflictGroup | VERIFIED | 30 lines; all 3 classes; `Literal["AUTO_RESOLVED", "HUMAN_REQUIRED"]`; imports ExtractedRule |
| `src/conflict/__init__.py` | Empty package initializer | VERIFIED | File exists |
| `src/conflict/role_config.py` | RoleConfig model and load_role_config() | VERIFIED | 20 lines; both symbols present and substantive |
| `src/storage/store.py` | save_rules() and load_rules() appended | VERIFIED | 40 lines; both functions present; ExtractedRule imported at top of file |
| `src/pipeline/rule_extractor.py` | RuleExtractor class and chunk_by_thread() | VERIFIED | 123 lines (min_lines: 60); both exports present; MODEL constant with TODO deprecation comment |
| `tests/test_extractor.py` | TEST-04: 5 test cases with mocked Anthropic client | VERIFIED | `test_extracts_at_least_one_rule_from_pricing_messages` present; all 5 tests PASS |
| `src/conflict/resolver.py` | ConflictResolver, compute_trust(), group_by_keyword(), TRUST_THRESHOLD, ROLE_WEIGHTS | VERIFIED | 176 lines (min_lines: 100); all 6 exported symbols present |
| `src/cli.py` | extract and conflicts subcommands | VERIFIED | `def extract` at line 65; `def conflicts` at line 109; both `@app.command()` decorated |
| `tests/test_conflict_resolver.py` | TEST-05: 8 test cases | VERIFIED | `test_detects_pricing_conflict` present; all 8 tests PASS |

### Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| `src/models/conflict.py` | `src/models/extracted_rule.py` | `ConflictCandidate.rule: ExtractedRule` | WIRED | Line 4: `from src.models.extracted_rule import ExtractedRule`; line 20: `rule: ExtractedRule` |
| `src/storage/store.py` | `src/models/extracted_rule.py` | `load_rules` returns `list[ExtractedRule]` | WIRED | Line 6: `from src.models.extracted_rule import ExtractedRule`; line 40: `ExtractedRule.model_validate(item)` |
| `tests/test_extractor.py` | `src/pipeline/rule_extractor.py` | `RuleExtractor(client=mock_client)` | WIRED | Lines 37, 62, 96: `RuleExtractor(client=mock_client)` |
| `src/pipeline/rule_extractor.py` | `src/models/extracted_rule.py` | `output_format=ExtractionBatch` | WIRED | Line 99: `output_format=ExtractionBatch` |
| `src/cli.py extract` | `src/pipeline/rule_extractor.py` | `RuleExtractor.extract_all(messages)` | WIRED | Line 79: `from src.pipeline.rule_extractor import RuleExtractor`; line 99: `extractor.extract_all(messages)` |
| `src/cli.py extract` | `src/storage/store.py` | `save_rules()` writes to `output/extracted/` | WIRED | Line 80: `from src.storage.store import load_messages, save_rules`; line 101: `save_rules(rules, out_path)` |
| `src/cli.py conflicts` | `src/storage/store.py` | `load_rules()` reads from `output/extracted/` | WIRED | Line 127: `from src.storage.store import load_rules`; line 151: `all_rules.extend(load_rules(rf))` |
| `src/cli.py conflicts` | `src/conflict/resolver.py` | `ConflictResolver().resolve(rules)` | WIRED | Line 125: `from src.conflict.resolver import ConflictResolver`; line 157: `resolver.resolve(all_rules)` |
| `src/conflict/resolver.py` | `src/models/conflict.py` | Returns `list[ConflictGroup]` with `ConflictCandidate` and `TrustBreakdown` | WIRED | Line 4: `from src.models.conflict import ConflictCandidate, ConflictGroup, TrustBreakdown`; line 151: `ConflictCandidate(rule=rule, trust=trust)` |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| EXTR-01 | 02-02 | LLM extracts rules from message chunks; returns empty array for no rules | SATISFIED | `RuleExtractor.extract()` calls `client.messages.parse(output_format=ExtractionBatch)`; `test_returns_empty_for_noise_messages` PASSES |
| EXTR-02 | 02-02 | Messages chunked by thread first, then by token count (10-20 per LLM call) | SATISFIED | `chunk_by_thread()` uses `defaultdict(list)` on `thread_id`; `MAX_MESSAGES_PER_CHUNK = 20`; `test_splits_into_multiple_chunks_when_over_limit` PASSES |
| EXTR-03 | 02-01, 02-02 | ExtractedRule includes source_ts linking back to originating message | SATISFIED | `source_ts: str` field in `ExtractedRule`; source_ts validation in `extract()` drops hallucinated values |
| EXTR-04 | 02-01 | ExtractedRule includes scope field to prevent phantom conflicts | SATISFIED | `scope: str` field in `ExtractedRule`; `group_by_keyword()` enforces scope equality guard |
| CONFL-01 | 02-01, 02-03 | System groups extracted rules by keyword topic | SATISFIED | `group_by_keyword()` uses keyword intersection; `test_detects_pricing_conflict` PASSES |
| CONFL-02 | 02-01, 02-03 | Trust score formula: (recency × 0.4) + (role_weight × 0.4) + (corroboration × 0.2) | SATISFIED | `compute_trust()` implements exact formula with specified ROLE_WEIGHTS dict |
| CONFL-03 | 02-03 | CLI conflict report displays trust score breakdown per candidate rule | SATISFIED | Rich Table columns: Recency, Role, Corroboration, Score; per-candidate rows in `conflicts` subcommand |
| CONFL-04 | 02-01, 02-03 | Operator can provide role config JSON mapping user IDs to explicit weights | SATISFIED | `RoleConfig` + `load_role_config()`; `--role-config` CLI option; `_role_weight()` checks `role_overrides[author_id]` first |
| CONFL-05 | 02-01, 02-03 | Auto-resolves when highest score > 0.75; flags remaining as HUMAN_REQUIRED | SATISFIED | `TRUST_THRESHOLD = 0.75`; `if top_score > TRUST_THRESHOLD: status = "AUTO_RESOLVED"`; `test_auto_resolves_when_top_score_exceeds_threshold` PASSES |
| CLI-01 | (Phase 1) | User can run `python -m src.cli ingest --source <path>` | SATISFIED | Delivered and verified in Phase 1 (see 01-VERIFICATION.md truth #7); `ingest` subcommand functional. NOTE: REQUIREMENTS.md traceability row still shows "Pending" — bookkeeping gap, not functional gap |
| CLI-02 | 02-03 | User can run `python -m src.cli conflicts` to view unresolved conflicts with trust score breakdowns | SATISFIED | `conflicts` subcommand present; Rich Table with breakdown columns; `HUMAN_REQUIRED` flag + exit code 1 |
| TEST-04 | 02-02 | test_extractor.py passes: extracts at least one rule, returns empty array for noise | SATISFIED | 5 tests in `TestRuleExtractor` and `TestChunkByThread`; all PASS with mocked client; no live API calls |
| TEST-05 | 02-03 | test_conflict_resolver.py passes: detects pricing conflict, applies trust scoring correctly | SATISFIED | 8 tests in `TestConflictDetection` and `TestTrustScoring`; all PASS; pure Python, no mocks needed |

**Orphaned requirements check:** REQUIREMENTS.md maps CLI-01 to Phase 2 in the traceability table but it was implemented in Phase 1 and no Phase 2 plan claimed it. The 02-RESEARCH explicitly notes "Already implemented in Phase 1; no changes needed." The REQUIREMENTS.md checkbox and traceability status should be updated to reflect completion — this is a documentation gap only.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `src/pipeline/rule_extractor.py` | 11 | `# TODO: deprecated model — migrate to claude-sonnet-4-6 before 2026-06-15` | Info | MODEL constant `"claude-sonnet-4-20250514"` — intentional deprecation notice per plan design decision; does not block functionality |

No blocker or warning anti-patterns found. The single TODO is a planned future migration, not an incomplete implementation.

### Human Verification Required

#### 1. End-to-End Pipeline with Live API

**Test:** Set `ANTHROPIC_API_KEY`, run `python -m src.cli ingest --source <slack_export.json>`, then `python -m src.cli extract`, then `python -m src.cli conflicts`
**Expected:** ingest writes normalized messages; extract calls Anthropic API and writes extracted rules JSON files to output/extracted/; conflicts displays a Rich Table with per-rule trust score breakdowns (Recency, Role, Corroboration, Score columns) and prints HUMAN_REQUIRED for any unresolved conflicts, exiting with code 1 if present
**Why human:** The `extract` subcommand requires a live Anthropic API key and real Slack data to exercise the LLM extraction path. The mocked tests prove the wiring is correct but cannot validate that the LLM actually returns properly structured ExtractedRule output in production.

### Test Suite Results

All 28 tests pass across three test modules:

- `tests/test_conflict_resolver.py`: 8/8 PASS (TestConflictDetection × 3, TestTrustScoring × 5)
- `tests/test_extractor.py`: 5/5 PASS (TestRuleExtractor × 3, TestChunkByThread × 2)
- `tests/test_ingestor.py`: 15/15 PASS (Phase 1 regression — zero regressions)

**Total: 28 passed in 0.33s**

### Commits Verified

All task commits cited in SUMMARY files are present in git history:

| Commit | Plan | Description |
|--------|------|-------------|
| `35376f7` | 02-01 Task 1 | Create ExtractedRule, ExtractionBatch, and conflict Pydantic models |
| `56853ea` | 02-01 Task 2 | Implement RoleConfig loader and extend storage for ExtractedRule |
| `c8dfd22` | 02-02 Task 1 | Add failing tests for RuleExtractor (RED) |
| `58b76ca` | 02-02 Task 2 | Implement RuleExtractor with thread-first chunking (GREEN) |
| `965011a` | 02-03 Task 1 | Implement ConflictResolver with trust scoring and keyword grouping |
| `f6b8834` | 02-03 Task 2a | Write resolver test suite (8 cases) |
| `b799d3e` | 02-03 Task 2b | Add extract and conflicts CLI subcommands |

### Documentation Gap (Non-Blocking)

`REQUIREMENTS.md` traceability table shows `CLI-01 | Phase 2 | Pending` but the `ingest` command was implemented in Phase 1 (commits `2380617`, `0d1c915`) and verified in Phase 1 (01-VERIFICATION.md). The 02-RESEARCH explicitly identified this as "Already implemented in Phase 1; no changes needed." This is a bookkeeping gap in REQUIREMENTS.md — both the checkbox (`- [ ] **CLI-01**`) and the traceability row status should read "Complete." This does not affect functionality.

---

_Verified: 2026-05-17T21:30:00Z_
_Verifier: Claude (gsd-verifier)_
