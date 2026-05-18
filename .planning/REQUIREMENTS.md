# Requirements: Company Brain (Noledge)

**Defined:** 2026-05-16
**Core Value:** Surface the fact that your team has contradictory processes — "you have 3 different refund policies, here they are" — so companies can see and resolve what's buried in their Slack history.

## v1 Requirements

### Ingestion

- [x] **INGEST-01**: User can run `ingest --source <file>` on a Slack export JSON and receive normalized RawMessage records written to raw/slack/processed/
- [x] **INGEST-02**: Ingestor traverses thread replies via thread_ts so reply messages are included in extraction context (not just top-level messages)
- [x] **INGEST-03**: Ingestor filters out bot messages (by bot_id presence) and system messages (by subtype) before producing RawMessage records
- [x] **INGEST-04**: Ingestor applies hardcoded role map to assign author_role to known usernames; unmapped users get author_role = None
- [ ] **INGEST-05**: Ingestor implements abstract BaseIngestor interface so future source parsers (Teams, email) can be added without changing downstream code

### Extraction

- [x] **EXTR-01**: System uses LLM to extract decision rules, pricing rules, exceptions, and escalation paths from message chunks; returns empty array when no rules exist
- [x] **EXTR-02**: Messages are chunked by thread first, then by token count (10-20 messages per LLM call) to prevent lost-in-the-middle failures
- [x] **EXTR-03**: Every ExtractedRule includes source provenance (source_ts field) linking back to the originating message
- [x] **EXTR-04**: ExtractedRule includes a scope field (e.g. "enterprise pricing", "free-tier refunds") to prevent phantom conflicts from same-keyword different-scope grouping

### Conflict Resolution

- [x] **CONFL-01**: System groups extracted rules by keyword topic to identify potential conflicts
- [x] **CONFL-02**: System computes trust score per conflicting rule: score = (recency × 0.4) + (role_weight × 0.4) + (corroboration × 0.2) with role_weights {founder: 1.0, head_of: 0.8, manager: 0.6, lead: 0.5, default: 0.3}
- [x] **CONFL-03**: CLI conflict report displays trust score breakdown (recency component, role component, corroboration component) for each candidate rule
- [x] **CONFL-04**: Operator can provide a config file mapping Slack user IDs to explicit role weights, overriding the title-based heuristic
- [x] **CONFL-05**: System auto-resolves conflicts where highest-scoring candidate exceeds 0.75; flags remaining conflicts as HUMAN_REQUIRED and prints to CLI

### Compilation

- [x] **COMP-01**: System uses LLM to compile a set of resolved ExtractedRules into a structured Skill JSON following the Skill Pydantic model
- [x] **COMP-02**: Skill JSON output is validated against the Skill Pydantic model before writing; invalid output triggers a visible error (not silent failure)
- [x] **COMP-03**: System writes validated Skill JSON to skills/{skill_name}.json

### Wiki Output

- [x] **WIKI-01**: System generates a human-readable Markdown wiki page per skill at wiki/processes/{skill_name}.md with: confidence score, version, source count, plain-English summary, decision rules as bullet points, conflicts resolved, source URLs
- [x] **WIKI-02**: System updates wiki/index.md to include the new skill page after each generation
- [x] **WIKI-03**: System appends a timestamped entry to wiki/log.md after each compilation run

### CLI

- [ ] **CLI-01**: User can run `python -m src.cli ingest --source <path>` to parse a Slack export and produce normalized records
- [x] **CLI-02**: User can run `python -m src.cli conflicts` to view all unresolved conflicts, see trust score breakdowns, and identify HUMAN_REQUIRED items requiring manual resolution
- [x] **CLI-03**: User can run `python -m src.cli lint` to validate all files in skills/ against the Skill Pydantic schema and report any invalid files
- [x] **CLI-04**: User can run `python -m src.cli query "<text>"` to search skills/ and wiki/ for keyword matches and return matching content

### Tests & Fixtures

- [x] **TEST-01**: tests/fixtures/sample_slack.json exists with ~20 messages across 2 threads containing a pricing conflict (two authors giving contradicting values)
- [x] **TEST-02**: Test fixture contains a refund rule with an exception for annual customers
- [x] **TEST-03**: Test fixture contains noise messages that should produce zero extracted rules (validates extractor doesn't hallucinate)
- [x] **TEST-04**: test_extractor.py passes: extracts at least one rule from the fixture, returns empty array for noise messages
- [x] **TEST-05**: test_conflict_resolver.py passes: detects the pricing conflict, applies trust scoring, auto-resolves or flags correctly based on score vs. 0.75 threshold

## v2 Requirements

### Conflict Quality

- **CONFL-V2-01**: Conflict queue ranked by impact (number of contradicting source messages, keyword frequency across channels)
- **CONFL-V2-02**: Per-conflict resolution notes stored in JSON alongside skill file (human annotation persisted across runs)
- **CONFL-V2-03**: Conflict report exportable to standalone Markdown file for sharing outside the CLI

### Extraction Quality

- **EXTR-V2-01**: Embeddings-based semantic conflict grouping replaces keyword matching (same concept, different words)
- **EXTR-V2-02**: Async extraction for larger exports (AsyncAnthropic client + pytest-asyncio)
- **EXTR-V2-03**: Incremental re-extraction — only re-process messages newer than last ingest run

### Source Connectors

- **CONN-V2-01**: Microsoft Teams export parser implementing BaseIngestor interface
- **CONN-V2-02**: Additional export format support (email, Notion, Zendesk) as separate BaseIngestor implementations

## Out of Scope

| Feature | Reason |
|---------|--------|
| Live Slack API (OAuth, webhooks) | Triples scope; export files are sufficient to prove the concept |
| Web UI or dashboard | CLI is sufficient; UI deferred until market validation |
| Multi-tenant / auth | Single-operator tool for Phase 1 |
| Email, Notion, Zendesk parsers | Slack only in Phase 1; BaseIngestor interface sets up for later |
| Embeddings-based similarity | Keyword match is sufficient to prove conflict detection; embeddings add infrastructure complexity |
| Trust model learning | Static heuristic in Phase 1; learning requires data from human decisions over time |
| MCP server exposure | Agent runtime integration deferred until skill format is stable |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| INGEST-01 | Phase 1 | Complete |
| INGEST-02 | Phase 1 | Complete |
| INGEST-03 | Phase 1 | Complete |
| INGEST-04 | Phase 1 | Complete |
| INGEST-05 | Phase 1 | Pending |
| TEST-01 | Phase 1 | Complete |
| TEST-02 | Phase 1 | Complete |
| TEST-03 | Phase 1 | Complete |
| EXTR-01 | Phase 2 | Complete |
| EXTR-02 | Phase 2 | Complete |
| EXTR-03 | Phase 2 | Complete |
| EXTR-04 | Phase 2 | Complete |
| CONFL-01 | Phase 2 | Complete |
| CONFL-02 | Phase 2 | Complete |
| CONFL-03 | Phase 2 | Complete |
| CONFL-04 | Phase 2 | Complete |
| CONFL-05 | Phase 2 | Complete |
| CLI-01 | Phase 2 | Pending |
| CLI-02 | Phase 2 | Complete |
| TEST-04 | Phase 2 | Complete |
| TEST-05 | Phase 2 | Complete |
| COMP-01 | Phase 3 | Complete |
| COMP-02 | Phase 3 | Complete |
| COMP-03 | Phase 3 | Complete |
| WIKI-01 | Phase 3 | Complete |
| WIKI-02 | Phase 3 | Complete |
| WIKI-03 | Phase 3 | Complete |
| CLI-03 | Phase 3 | Complete |
| CLI-04 | Phase 3 | Complete |

**Coverage:**
- v1 requirements: 29 total
- Mapped to phases: 29
- Unmapped: 0 ✓

---
*Requirements defined: 2026-05-16*
*Last updated: 2026-05-16 — phase assignments added after roadmap creation*
