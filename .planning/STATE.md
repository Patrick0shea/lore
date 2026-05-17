# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-05-16)

**Core value:** Surface the fact that your team has contradictory processes — "you have 3 different refund policies, here they are" — so companies can see and resolve what's buried in their Slack history.
**Current focus:** Phase 2 complete — all extraction and conflict detection plans done; Phase 3 next

## Current Position

Phase: 2 of 3 (Extraction and Conflict Core) — COMPLETE
Plan: 3 of 3 in current phase — DONE (Phase 3 next)
Status: 02-03 complete, full ingest->extract->conflicts pipeline operational
Last activity: 2026-05-17 — Completed 02-03 (ConflictResolver, trust scoring, extract/conflicts CLI, 8-case test suite)

Progress: [██████████] 100% (Phase 2 complete)

## Performance Metrics

**Velocity:**
- Total plans completed: 6
- Average duration: ~2 min
- Total execution time: ~13 min

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 4/4 | ~8 min | ~2 min |
| 02-extraction-and-conflict-core | 3/3 | ~8 min | ~2.7 min |

**Recent Trend:**
- Last 5 plans: 01-03 (~2 min), 01-04 (~2 min), 02-01 (~2 min), 02-02 (~3 min), 02-03 (~3 min)
- Trend: Fast — all plans executed in under 5 min

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Init]: Keyword matching for conflict grouping (not embeddings) — avoids infrastructure complexity in Phase 1
- [Init]: Trust score threshold 0.75 for auto-resolve — tunable parameter, calibrate during Phase 1 testing
- [Init]: CLI-only interface — no UI needed to prove the concept
- [Init]: Conflict detection as primary demo value — this is what makes customers say "I need this"
- [01-01]: author_role typed as str|None (not Enum) — keeps model flexible for evolving ROLE_MAP without schema migration
- [01-01]: BaseIngestor uses abc.ABC only (no Pydantic BaseModel) — avoids MRO issues
- [01-01]: SlackIngestor imported lazily in CLI — --help works before plan 01-02 exists
- [01-03]: thread_broadcast NOT filtered — has user field, must survive bot/subtype filter in SlackIngestor
- [01-03]: U003 (carol) not in ROLE_MAP — tests author_role=None case without extra setup
- [01-03]: sample_users_data returns dict[str,dict] — matches SlackIngestor.__init__ expected interface
- [01-02]: channel = source.parent.name — correct for real Slack exports (dir = channel name); in tests parent = "fixtures"
- [01-02]: ROLE_MAP in slack_ingestor.py not base_ingestor.py — Slack-specific, future ingestors define own maps
- [01-02]: load_users() returns {} on missing file (no raise) — CLI continues with user_id as author_name fallback
- [01-02]: SlackIngestor accepts pre-loaded users dict — decouples file I/O from parsing, cleaner testability
- [01-04]: @app.callback(invoke_without_command=True) forces multi-command mode — canonical Typer fix for single-command promotion issue
- [02-01]: TRUST_THRESHOLD constant deferred to src/conflict/resolver.py (plan 02-03) — belongs with resolution logic, not data contracts
- [02-01]: ExtractedRule.source_ts stored as str (not float) — preserves Slack timestamp precision (e.g., "1700000001.000100")
- [02-01]: save_rules() uses join of model_dump_json() — exact same pattern as save_messages() for consistency
- [02-02]: Client injection over module-level anthropic import — tests pass MagicMock directly, no live API key needed
- [02-02]: source_ts validation drops hallucinated rules silently (warning log only) — Phase 2 tolerance policy
- [02-02]: MODEL constant has TODO deprecation comment — migrate to claude-sonnet-4-6 before 2026-06-15
- [02-03]: SINGLETON_CORROBORATION=1.0 — no peers means no contradiction, treated as full corroboration
- [02-03]: group_by_keyword() uses greedy single-pass assignment — adequate for current scale, revisit with graph approach if rule count exceeds thousands
- [02-03]: conflicts CLI exits 0 when no rules directory found — graceful not error, user may not have run extract yet
- [02-03]: conflicts CLI exits 1 only on HUMAN_REQUIRED — enables CI/CD pipeline gating

### Pending Todos

- Phase 3: Compilation and output (if planned)

### Blockers/Concerns

- Trust score threshold 0.75 has no empirical basis for this domain — treat as tunable, audit auto-resolved conflicts during Phase 1 testing
- Real Slack export shape varies by plan tier (free vs Business+ vs Enterprise Grid) — validate ingestor against at least two real exports before declaring Phase 1 complete
- Extraction prompt quality requires iteration against real data — budget time for prompt engineering in Phase 2

## Session Continuity

Last session: 2026-05-17
Stopped at: Completed 02-03-PLAN.md (ConflictResolver, CLI pipeline, resolver tests). Phase 2: 3/3 plans COMPLETE.
Resume file: None
