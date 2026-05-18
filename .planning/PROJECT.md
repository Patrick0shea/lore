# Company Brain

## What This Is

A knowledge compiler that ingests Slack export JSON, extracts implicit process knowledge and decision rules, detects conflicts between contradicting sources, and outputs structured Skill JSON files + Markdown wiki documentation that AI agents can consume. Shipped as a CLI tool (no UI, no live API, no database) — the full pipeline runs ingest → extract → conflicts → compile → lint → query on a Slack export.

## Core Value

Surface the fact that your team has contradictory processes — "you have 3 different refund policies, here they are" — so companies can see and resolve what's buried in their Slack history.

## Requirements

### Validated

- ✓ Ingest Slack export JSON into normalized RawMessage records — v1.0
- ✓ Extract decision rules, pricing rules, exceptions, and escalation paths from message chunks using LLM — v1.0
- ✓ Detect conflicts between extracted rules (keyword-match grouping) — v1.0
- ✓ Trust-score conflicts and auto-resolve high-confidence ones; flag low-confidence ones for human review via CLI — v1.0
- ✓ Compile resolved rules into structured Skill JSON (Pydantic-validated) — v1.0
- ✓ Write human-readable wiki markdown pages per skill — v1.0
- ✓ CLI interface: ingest, extract, conflicts, compile, lint, query commands — v1.0
- ✓ Test fixture with pricing conflict + refund exception + noise messages — v1.0

### Active

- [ ] Validate SlackIngestor against real Slack exports (free tier, Business+, Enterprise Grid shapes)
- [ ] Calibrate TRUST_THRESHOLD (currently 0.75) against real data
- [ ] Migrate MODEL constant to claude-sonnet-4-6 before 2026-06-15 deprecation
- [ ] Abstract BaseIngestor to enable non-Slack connectors (email, Notion, Zendesk)
- [ ] Embeddings-based similarity for conflict grouping (replace keyword match)

### Out of Scope

- Live Slack API — use exports only; may revisit in v2.0
- Web UI or dashboard — CLI only; defer to future milestone
- Multi-tenant / auth — single-user tool for now
- Email, Notion, Zendesk connectors — Slack only in v1.0
- Trust model learning over time — static heuristic, upgrade to embeddings in later milestone
- MCP server exposure of skills — future integration

## Context

Shipped v1.0 with 2,076 LOC Python. Tech stack: Python 3.11+, Anthropic SDK (claude-sonnet-4-20250514), Pydantic v2, Rich, Typer, pytest — plain JSON + Markdown storage (no database).

Test suite: 41 tests operational across all phases, all passing. Average plan execution: ~2 min.

Known gaps from v1.0: threshold 0.75 has no empirical basis, real export shape validation not yet done, extraction prompt quality requires iteration on real data.

## Constraints

- **Tech stack**: Python 3.11+, Anthropic SDK only — specified, no deviation
- **Storage**: Plain JSON + Markdown — no database in v1.0
- **LLM**: claude-sonnet-4-20250514 for all calls — explicit model pin (migrate to claude-sonnet-4-6 before 2026-06-15)
- **Scope**: Slack exports only — no live connectors until v2.0+
- **Build philosophy**: Simplest version that proves the concept; no premature abstraction

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Keyword matching for conflict grouping | Embeddings add complexity; upgrade later | ✓ Good — adequate for current scale, revisit when rule count exceeds thousands |
| Trust score threshold 0.75 for auto-resolve | Simple heuristic; tune based on real data | ⚠️ Revisit — no empirical basis; calibrate against real exports |
| CLI-only interface | No UI needed to prove the concept | ✓ Good — clean pipeline, easily scriptable |
| Conflict detection as primary demo value | This is what makes customers say "I need this" | ✓ Good — conflict report is the "aha" moment |
| author_role typed as str\|None (not Enum) | Keeps model flexible for evolving ROLE_MAP | ✓ Good — no schema migration needed when roles change |
| BaseIngestor uses abc.ABC only (not Pydantic) | Avoids MRO issues | ✓ Good — clean ABC pattern |
| Client injection over module-level import in RuleExtractor | Tests pass MagicMock directly, no live API key | ✓ Good — 41 tests run without API access |
| SINGLETON_CORROBORATION=1.0 | No peers means no contradiction — full corroboration | ✓ Good — mathematically consistent |
| compile gates on HUMAN_REQUIRED before any LLM call | COMP-02 requires visible blocking behavior | ✓ Good — enables CI/CD pipeline gating |
| WikiWriter uses f-string composition only | No Jinja2 or template engine; minimal deps | ✓ Good — zero new dependencies |
| conflicts CLI exits 1 only on HUMAN_REQUIRED | Enables CI/CD pipeline gating | ✓ Good — clear contract for automation |

---
*Last updated: 2026-05-18 after v1.0 milestone*
