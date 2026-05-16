# Company Brain

## What This Is

A knowledge compiler that ingests Slack export JSON, extracts implicit process knowledge and decision rules, detects conflicts between contradicting sources, and outputs structured skill files + wiki documentation that AI agents can consume. Built for companies to run on their own Slack exports — Phase 1 is a CLI tool with no UI, no live API, no database.

## Core Value

Surface the fact that your team has contradictory processes — "you have 3 different refund policies, here they are" — so companies can see and resolve what's buried in their Slack history.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Ingest Slack export JSON into normalized RawMessage records
- [ ] Extract decision rules, pricing rules, exceptions, and escalation paths from message chunks using LLM
- [ ] Detect conflicts between extracted rules (keyword-match grouping)
- [ ] Trust-score conflicts and auto-resolve high-confidence ones; flag low-confidence ones for human review via CLI
- [ ] Compile resolved rules into structured Skill JSON (Pydantic-validated)
- [ ] Write human-readable wiki markdown pages per skill
- [ ] CLI interface: ingest, query, lint, conflicts commands
- [ ] Test fixture with pricing conflict + refund exception + noise messages

### Out of Scope

- Live Slack API — use exports only; Phase 1 constraint
- Web UI or dashboard — CLI only; defer to future
- Multi-tenant / auth — single-user tool for now
- Email, Notion, Zendesk connectors — Slack only in Phase 1
- Embeddings-based similarity — keyword match only; TODO for later
- Trust model learning over time — static heuristic in Phase 1
- MCP server exposure of skills — future integration

## Context

- The "aha" demo moment is conflict detection — showing a customer their own contradictory policies surfaced from Slack is the hook
- Agent runtime for skill files is not decided yet; Phase 1 focus is the extraction/compilation pipeline
- Scale assumption: small exports (hundreds of messages), so no chunking/batching optimization needed in Phase 1
- Product for other companies to run on their own Slack data; "Noledge" is the repo name, product naming TBD
- Tech stack is fully specified: Python 3.11+, Anthropic SDK (claude-sonnet-4-20250514), Pydantic, Rich, pytest, plain JSON + Markdown storage

## Constraints

- **Tech stack**: Python 3.11+, Anthropic SDK only — specified, no deviation
- **Storage**: Plain JSON + Markdown — no database in Phase 1
- **LLM**: claude-sonnet-4-20250514 for all calls — explicit model pin
- **Scope**: Slack exports only — no live connectors until Phase 2+
- **Build philosophy**: Simplest version that proves the concept; no premature abstraction

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|------------|
| Keyword matching for conflict grouping | Embeddings add complexity; TODO upgrade later | — Pending |
| Trust score threshold 0.75 for auto-resolve | Simple heuristic; tune based on real data | — Pending |
| CLI-only interface | No UI needed to prove the concept | — Pending |
| Conflict detection as primary demo value | This is what makes customers say "I need this" | — Pending |

---
*Last updated: 2026-05-16 after initialization*
