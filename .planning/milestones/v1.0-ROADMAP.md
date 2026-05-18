# Roadmap: Company Brain (Noledge)

## Overview

Three phases follow the mandatory build order: Foundation establishes the data contracts and ingestor so real Slack data flows in; Extraction and Conflict Core delivers the actual product value — detecting contradictory rules is the demo moment that justifies everything else; Compilation and Output turns resolved rules into consumable artifacts and completes the CLI. Nothing in Phase 3 is worth building until Phase 2's conflict detection works reliably.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Pydantic models, storage layer, Slack ingestor, and test fixtures — everything downstream depends on these contracts
- [x] **Phase 2: Extraction and Conflict Core** - LLM extraction, conflict detection, trust scoring, and human review CLI — this is the product (completed 2026-05-17)
- [x] **Phase 3: Compilation and Output** - Compiler, wiki writer, and full CLI surface area (completed 2026-05-18)

## Phase Details

### Phase 1: Foundation
**Goal**: Normalized Slack data flows into the system with correct thread handling, bot filtering, and role assignment — providing the raw material that extraction depends on
**Depends on**: Nothing (first phase)
**Requirements**: INGEST-01, INGEST-02, INGEST-03, INGEST-04, INGEST-05, TEST-01, TEST-02, TEST-03
**Success Criteria** (what must be TRUE):
  1. User can run `ingest --source <file>` on a Slack export and find normalized RawMessage records written to disk, including thread replies
  2. Bot messages and system messages are absent from the output without any manual filtering step
  3. Known usernames in the export have author_role assigned; unmapped users show author_role as None
  4. Test fixture exists with a pricing conflict, a refund exception, and noise messages that are clearly identifiable by reading the JSON
  5. BaseIngestor interface exists such that adding a new parser requires implementing one class, not modifying any existing pipeline code
**Plans**: 4 plans

Plans:
- [x] 01-01-PLAN.md — Pydantic models (RawMessage), BaseIngestor ABC, storage I/O layer, Typer CLI scaffold
- [x] 01-02-PLAN.md — SlackIngestor with thread handling, bot filtering, and role assignment (TDD)
- [x] 01-03-PLAN.md — Test fixtures: sample_slack.json, users.json, pytest conftest
- [x] 01-04-PLAN.md — Gap closure: register `ingest` as named Typer subcommand (multi-command mode)

### Phase 2: Extraction and Conflict Core
**Goal**: The system surfaces contradictory rules buried in Slack history — showing users "you have 3 different refund policies, here they are" with trust score breakdowns and a human review checkpoint
**Depends on**: Phase 1
**Requirements**: EXTR-01, EXTR-02, EXTR-03, EXTR-04, CONFL-01, CONFL-02, CONFL-03, CONFL-04, CONFL-05, CLI-01, CLI-02, TEST-04, TEST-05
**Success Criteria** (what must be TRUE):
  1. User can run `python -m src.cli ingest` and then `python -m src.cli conflicts` and see a conflict report with trust score breakdowns (recency, role, corroboration components visible separately)
  2. The pricing conflict in the test fixture is detected and displayed; noise messages produce zero extracted rules
  3. Conflicts scoring above 0.75 are auto-resolved; conflicts below 0.75 are printed as HUMAN_REQUIRED and block downstream compilation
  4. User can provide a config file mapping Slack user IDs to explicit role weights and see those weights reflected in the conflict report
  5. Every extracted rule in the output traces back to a source message timestamp (source_ts present and non-null)
**Plans**: 3 plans

Plans:
- [ ] 02-01-PLAN.md — Pydantic data contracts (ExtractedRule, ConflictGroup, TrustBreakdown, RoleConfig) and storage extension
- [ ] 02-02-PLAN.md — RuleExtractor with thread-first chunking and provenance validation (TDD)
- [ ] 02-03-PLAN.md — ConflictResolver with trust scoring, conflicts CLI subcommand, and resolver tests

### Phase 3: Compilation and Output
**Goal**: Resolved rules become structured Skill JSON files and human-readable wiki pages; the full CLI surface is complete and validates correctly
**Depends on**: Phase 2
**Requirements**: COMP-01, COMP-02, COMP-03, WIKI-01, WIKI-02, WIKI-03, CLI-03, CLI-04
**Success Criteria** (what must be TRUE):
  1. User can run the pipeline end-to-end on the test fixture and find a valid Skill JSON file in skills/ and a Markdown page in wiki/processes/ with no manual steps between conflict resolution and wiki output
  2. User can run `python -m src.cli lint` and see a pass/fail report listing any skills/ files that violate the Pydantic schema by name
  3. User can run `python -m src.cli query "<text>"` and see matching content from skills/ and wiki/ returned to the terminal
  4. wiki/index.md and wiki/log.md are updated automatically after each compilation run without manual editing
**Plans**: 3 plans

Plans:
- [x] 03-01-PLAN.md — Skill Pydantic model, SkillCompiler (LLM-backed), store.py extensions, and test suite
- [x] 03-02-PLAN.md — WikiWriter (Markdown generation, index, log) and compile CLI subcommand
- [ ] 03-03-PLAN.md — lint and query CLI subcommands and end-to-end smoke test

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 4/4 | Complete   | 2026-05-17 |
| 2. Extraction and Conflict Core | 3/3 | Complete   | 2026-05-17 |
| 3. Compilation and Output | 3/3 | Complete    | 2026-05-18 |
