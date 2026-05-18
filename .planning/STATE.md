# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-05-16)

**Core value:** Surface the fact that your team has contradictory processes — "you have 3 different refund policies, here they are" — so companies can see and resolve what's buried in their Slack history.
**Current focus:** Phase 3 COMPLETE — all 3 plans done; lint and query CLI subcommands operational; full E2E smoke test verified

## Current Position

Phase: 3 of 3 (Compilation and Output) — COMPLETE
Plan: 3 of 3 in current phase — DONE
Status: 03-03 complete, lint + query CLI subcommands, E2E smoke test verified, 41-test suite operational
Last activity: 2026-05-18 — Completed 03-03 (lint subcommand, query subcommand, end-to-end smoke test)

Progress: [██████████] 100% (Phase 3: 3/3 plans complete — ALL PHASES DONE)

## Performance Metrics

**Velocity:**
- Total plans completed: 7
- Average duration: ~2 min
- Total execution time: ~15 min

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 4/4 | ~8 min | ~2 min |
| 02-extraction-and-conflict-core | 3/3 | ~8 min | ~2.7 min |
| 03-compilation-and-output | 3/3 | ~6 min | ~2 min |

**Recent Trend:**
- Last 5 plans: 02-01 (~2 min), 02-02 (~3 min), 02-03 (~3 min), 03-01 (~2 min), 03-02 (~2 min)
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
- [03-01]: SkillCompiler._get_next_version uses lazy load_skill import inside try/except — avoids circular import, falls back to version=1 on any read error
- [03-01]: confidence_score = mean of winning candidates' trust.total_score in AUTO_RESOLVED groups; 1.0 when no groups (uncontested rules have implicit full confidence)
- [03-01]: ValidationError not caught in SkillCompiler.compile() — COMP-02 requires visible errors; CLI caller catches and displays context
- [03-01]: MODEL constant duplicated in skill_compiler.py (not shared) — single-file scope is clearer at current scale
- [03-02]: WikiWriter uses f-string composition only — no Jinja2 or other template engine, keeps dependencies minimal
- [03-02]: _group_rules_by_scope uses id() comparison to track candidate membership — avoids Pydantic equality edge cases
- [03-02]: compile gates on HUMAN_REQUIRED before any LLM call — exits 1 with blocking topic keywords list (COMP-02)
- [03-02]: compile command uses @app.command(name="compile") with def compile_skills — avoids shadowing Python built-in
- [03-03]: lint exits 0 when skills/ dir missing or empty — graceful, user may not have run compile yet
- [03-03]: query breaks after first matching line per file — keeps output scannable without line flood
- [03-03]: query searches skills/*.json and wiki/**/*.md in a single candidate list pass

### Pending Todos

- All phases complete. Pre-launch: validate SlackIngestor against real exports; calibrate TRUST_THRESHOLD; migrate MODEL to claude-sonnet-4-6 before 2026-06-15.

### Blockers/Concerns

- Trust score threshold 0.75 has no empirical basis for this domain — treat as tunable, audit auto-resolved conflicts during Phase 1 testing
- Real Slack export shape varies by plan tier (free vs Business+ vs Enterprise Grid) — validate ingestor against at least two real exports before declaring Phase 1 complete
- Extraction prompt quality requires iteration against real data — budget time for prompt engineering in Phase 2

## Session Continuity

Last session: 2026-05-18
Stopped at: Completed 03-03-PLAN.md (lint subcommand, query subcommand, E2E smoke test). Phase 3: 3/3 complete. ALL PHASES DONE.
Resume file: None
