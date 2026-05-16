# Feature Research

**Domain:** LLM-powered knowledge extraction / process mining CLI tool (Slack export ingestion)
**Researched:** 2026-05-16
**Confidence:** MEDIUM — core categories well-established from competitor analysis and market research; some claims from single WebSearch sources flagged inline

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features that users assume exist in any tool of this type. Missing them makes the product feel broken or incomplete.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Ingest structured source data (Slack JSON) | Any extraction tool must parse its input format cleanly | LOW | Slack export JSON is well-documented; channels/, users.json, channels.json structure is consistent |
| Extract named entities and rules from text | Core purpose of any knowledge extraction tool | MEDIUM | Requires LLM prompting; output must be structured and repeatable |
| Deduplicate extracted rules | Without dedup, output is noise — users cannot trust it | MEDIUM | Keyword grouping sufficient for Phase 1; exact-match dedup before LLM call |
| Structured output format (JSON + Markdown) | Both machine-readable (for agents) and human-readable (for review) outputs are expected | LOW | JSON for skill files, Markdown for wiki pages — matches what downstream AI agents consume |
| CLI interface with explicit subcommands | Engineers expect named commands, not scripts; allows scripting and piping | LOW | `ingest`, `query`, `lint`, `conflicts` pattern is conventional for data pipeline CLIs |
| Progress feedback during processing | Batch LLM calls are slow; silent progress = user thinks tool crashed | LOW | Rich progress bars satisfy this; no async complexity needed |
| Error reporting with context | "Something went wrong" is not acceptable; which message, which channel, which extraction call failed | MEDIUM | Per-record error capture; continue-on-error default |
| Deterministic output for the same input | Re-running must not produce completely different results; trust is destroyed otherwise | MEDIUM | Temperature=0 on LLM calls; idempotent file writes |
| Source provenance on extracted rules | Users need to know where a rule came from (channel, message, timestamp) | MEDIUM | Required for conflict review — cannot resolve a conflict without knowing source |
| Human-readable conflict report | The primary value proposition; must be legible without tooling | LOW | Plain text or Markdown table of conflicts with context is sufficient |

### Differentiators (Competitive Advantage)

Features that set Company Brain apart from generic knowledge bases or simple Slack summarizers. These are where the product competes.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Conflict detection with semantic grouping | The "aha moment" — shows companies they have 3 different refund policies, not one | MEDIUM | Keyword grouping in Phase 1; upgrade to embeddings in Phase 2 |
| Trust scoring on extracted rules | Quantifies confidence in each rule so auto-resolution is defensible, not arbitrary | MEDIUM | Heuristic scoring (recency, channel authority, repetition) — no ML needed in Phase 1 |
| Auto-resolution of high-confidence conflicts | Reduces manual review burden; teams can trust the output without touching every flag | HIGH | Requires well-tuned threshold (0.75 suggested); wrong auto-resolution destroys trust faster than any other failure |
| Structured Skill JSON output (Pydantic-validated) | Agent-consumable output differentiates from wiki-only tools; positions product for AI agent runtime | MEDIUM | Pydantic schema catches malformed LLM output at write time |
| Conflict queue ranked by impact | Teams fix the highest-impact contradictions first — not just a flat list | MEDIUM | Sort by: number of contradicting sources, keyword frequency, channel authority |
| Per-skill wiki markdown pages | Human-readable documentation that non-engineers can act on, not just JSON artifacts | LOW | One file per skill domain; auto-generated headers, bullet rules, source citations |
| Lint command for output validation | Lets users verify their skill files are well-formed before relying on them | LOW | Check JSON schema, detect orphaned references, warn on empty rule sets |
| Incremental re-extraction (diff-aware) | Re-running on updated exports only processes new messages — critical for adoption | HIGH | Out of scope for Phase 1; include in Phase 2 planning |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem desirable but introduce disproportionate complexity or undermine the core value in Phase 1.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Live Slack API integration | Feels more "real-time" and modern than exports | Requires OAuth, token management, rate limiting, webhook handling — triples scope; export-first proves concept with zero infra | Stay on exports; add live API in Phase 2 once extraction is validated |
| Web UI / dashboard | Makes the product feel more polished | Builds a second product (frontend) before the first one (extraction) works; delays validation by months | CLI output with Rich formatting is sufficient for the demo moment |
| Embeddings-based semantic similarity | Better recall for conflict grouping | Requires vector store or external API; adds inference cost and latency; obscures why conflicts were detected | Keyword grouping is explainable and sufficient for Phase 1 demo |
| Multi-tenant auth / user isolation | Needed for SaaS product | Premature — single-user CLI mode validates the concept; auth is an entirely separate problem | Build as single-user tool; tenant isolation is a Phase 3+ concern |
| Email / Notion / Zendesk connectors | Broader data sources = richer knowledge | Each connector is a separate parsing project; spreads surface area before core extraction is proven | Ship Slack-only; validate demand for other sources from customers |
| LLM provider abstraction layer | Seems good engineering practice | Creates an abstraction with one implementation — adds indirection without benefit; locks no one in since the abstraction isn't tested with alternatives | Pin to claude-sonnet-4-20250514 explicitly; refactor if second provider is actually needed |
| Trust model learning over time | ML-style improvement sounds compelling | Requires feedback loop, labelled data, model versioning — none of which exist yet | Static heuristic (recency + channel + repetition) with a tunable threshold; collect feedback data for later |
| Real-time conflict notifications | Push alerts when new conflicts are detected | Requires persistent process, notification infrastructure, and Slack API — none of which fit Phase 1 | Conflicts surface on CLI run; notification is a Phase 2+ feature |
| Auto-generated process diagrams / flowcharts | Visual output looks impressive in demos | Diagram generation from extracted rules is a separate hard problem; Mermaid output is brittle and often wrong | Wiki Markdown with structured rule lists is sufficient; diagrams are a Phase 3 nice-to-have |

---

## Feature Dependencies

```
[Slack JSON Ingestion]
    └──requires──> [Message normalization / channel mapping]
                       └──requires──> [Chunking into extraction windows]
                                          └──requires──> [LLM Rule Extraction]
                                                             ├──requires──> [Structured Skill JSON output]
                                                             │                  └──enhances──> [Wiki Markdown pages]
                                                             └──requires──> [Source Provenance tagging]
                                                                                └──requires──> [Conflict Detection]
                                                                                                   └──requires──> [Trust Scoring]
                                                                                                                      └──requires──> [Auto-resolution / Human-review flagging]

[CLI: ingest] ──drives──> [Ingestion + Extraction]
[CLI: conflicts] ──drives──> [Conflict Detection + Trust Scoring + Report]
[CLI: lint] ──drives──> [Skill JSON validation]
[CLI: query] ──drives──> [Skill JSON read + search]

[Incremental update] ──depends on──> [Completed ingestion pipeline] (Phase 2 only)
[Embeddings conflict grouping] ──conflicts with──> [Keyword-only grouping] (choose one)
```

### Dependency Notes

- **Conflict Detection requires Source Provenance:** A conflict report without citations (channel, message timestamp, author) is useless — users cannot verify or resolve what they cannot trace.
- **Trust Scoring requires multiple extracted rules for the same topic:** Scoring only makes sense when there are candidates to compare; single-rule topics skip scoring.
- **Auto-resolution requires Trust Scoring:** The threshold (0.75) gates which conflicts get auto-resolved vs. flagged. Implement scoring before resolution logic.
- **Wiki Markdown enhances Skill JSON:** Wiki pages are derived from Skill JSON; JSON must be valid before wiki generation runs. Run Pydantic validation as a gate.
- **Embeddings conflict grouping conflicts with keyword-only grouping:** These are mutually exclusive strategies for the grouping step. Phase 1 uses keywords; Phase 2 can swap to embeddings. Do not try to run both simultaneously.

---

## MVP Definition

### Launch With (v1 — Phase 1)

Minimum viable product to demonstrate the conflict detection value proposition to a prospective customer.

- [ ] **Slack JSON ingestion** — parse channels/, users.json, channels.json into normalized RawMessage records; handle missing files gracefully
- [ ] **LLM rule extraction** — chunk messages, call Claude with structured prompt, return typed Rule objects with source provenance
- [ ] **Keyword-based conflict grouping** — group rules by topic keyword overlap; flag groups with contradicting content
- [ ] **Trust scoring (static heuristic)** — score each rule by recency, channel authority, and repetition count
- [ ] **Auto-resolution at 0.75 threshold** — auto-resolve high-confidence conflicts; flag low-confidence for human review
- [ ] **Structured Skill JSON output** — Pydantic-validated; one file per skill domain
- [ ] **Wiki Markdown generation** — one page per skill with rules, sources, and conflict notes
- [ ] **CLI: ingest, query, lint, conflicts commands** — ingest runs the pipeline; conflicts shows the report; lint validates output; query searches skill files
- [ ] **Rich progress output** — visible progress during slow LLM batch calls; no silent hangs
- [ ] **Test fixture** — pricing conflict + refund exception + noise messages; used in CI and for demo

### Add After Validation (v1.x)

Features to add once the core extraction pipeline is working and the demo moment is validated with real users.

- [ ] **Conflict queue ranked by impact** — sort conflict report by number of contradicting sources and keyword frequency; helps teams prioritize
- [ ] **Per-conflict resolution notes** — let users annotate which rule wins and why; stored in JSON alongside skills
- [ ] **Export conflict report to Markdown** — standalone file for sharing in Confluence / Notion / email

### Future Consideration (v2+)

Features to defer until product-market fit is clear.

- [ ] **Incremental re-extraction (diff-aware)** — only process new messages in updated exports; requires message ID tracking and diff logic
- [ ] **Embeddings-based semantic conflict grouping** — better recall than keywords; requires vector store or API
- [ ] **Live Slack API ingestion** — real-time ingestion with OAuth and webhooks; replaces export workflow
- [ ] **MCP server exposure of Skill JSON** — serve skills to AI agent runtimes via Model Context Protocol
- [ ] **Trust model learning** — collect human resolution decisions as labelled data; improve scoring over time
- [ ] **Multi-source connectors** — email, Notion, Zendesk; each is a separate parsing project

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Slack JSON ingestion | HIGH | LOW | P1 |
| LLM rule extraction | HIGH | MEDIUM | P1 |
| Conflict detection | HIGH | MEDIUM | P1 |
| Trust scoring | HIGH | MEDIUM | P1 |
| Auto-resolution | HIGH | MEDIUM | P1 |
| Skill JSON output (Pydantic) | HIGH | LOW | P1 |
| Wiki Markdown generation | MEDIUM | LOW | P1 |
| CLI subcommands (ingest/conflicts/lint/query) | HIGH | LOW | P1 |
| Rich progress output | MEDIUM | LOW | P1 |
| Source provenance tagging | HIGH | LOW | P1 |
| Test fixture with conflicts | HIGH | LOW | P1 |
| Conflict queue ranked by impact | MEDIUM | LOW | P2 |
| Per-conflict resolution notes | MEDIUM | LOW | P2 |
| Export conflict report to Markdown | LOW | LOW | P2 |
| Incremental re-extraction | HIGH | HIGH | P3 |
| Embeddings conflict grouping | MEDIUM | HIGH | P3 |
| Live Slack API | HIGH | HIGH | P3 |
| MCP server exposure | MEDIUM | MEDIUM | P3 |
| Web UI / dashboard | LOW | HIGH | P3 — anti-feature for Phase 1 |

**Priority key:**
- P1: Must have for Phase 1 launch
- P2: Add after core pipeline validated
- P3: Future milestone / anti-feature for now

---

## Competitor Feature Analysis

Research found no direct competitor that does exactly this (conflict-first knowledge extraction from Slack exports as a CLI tool). Closest analogues are:

| Feature | Guru/Tettra (knowledge base SaaS) | Fini (AI knowledge base with conflict detection) | Company Brain (Phase 1) |
|---------|-----------------------------------|--------------------------------------------------|------------------------|
| Slack ingestion | Live API integration | Live API or doc upload | Export JSON only |
| Conflict detection | Passive (version history, voting) | Active (reasoning-first, pre-ingestion scan) | Active (post-extraction, keyword-grouped) |
| Conflict resolution | Manual human review | Human review queue ranked by query volume | Auto-resolve high-confidence + flag low-confidence |
| Output format | Web UI + search | Web UI + API | Skill JSON + Wiki Markdown (agent-consumable) |
| Source provenance | Source links | Source citations | Channel + message + timestamp |
| Pricing rules extraction | None — general KB | None — general KB | Explicit LLM prompt target |
| CLI interface | None | None | Primary interface |
| Agent-consumable output | No | No (REST API only) | Yes — Pydantic-validated Skill JSON |

Key insight: Guru and Tettra treat conflict detection as a governance workflow problem (who owns the truth). Fini treats it as a reasoning problem (don't answer until resolved). Company Brain treats it as a **discovery problem** — surfacing conflicts companies don't know they have. This is a distinct and defensible position.

---

## Sources

- [How 7 AI Knowledge Bases Detect Conflicting Answers (2026) — Fini Labs](https://www.usefini.com/guides/ai-knowledge-base-conflicting-answers) — MEDIUM confidence; single source, no official doc verification
- [Best Guru Alternatives 2026 — Glitter AI](https://www.glitter.io/blog/knowledge-sharing/best-guru-alternatives) — LOW confidence; marketing site
- [Notion vs Tettra (2026) — Docsie](https://www.docsie.io/vs/notion-vs-tettra/) — LOW confidence; comparison site
- [KARMA: Multi-Agent LLM Knowledge Graph Enrichment — OpenReview 2025](https://openreview.net/pdf?id=k0wyi4cOGy) — MEDIUM confidence; peer-reviewed paper on conflict resolution agents
- [LLM Wiki: Karpathy's Local Knowledge Base Pattern (2026)](https://www.kunalganglani.com/blog/llm-wiki-karpathy-local-knowledge-base) — LOW confidence; single blog post
- [Best Process Mining Tools Compared (2026) — KYP.ai](https://kyp.ai/process-mining-software-comparison/) — LOW confidence; vendor site
- [AI Knowledge Base Guide — Slack (2026)](https://slack.com/blog/productivity/what-is-an-ai-knowledge-base-tools-features-and-best-practices) — MEDIUM confidence; official Slack blog

---
*Feature research for: LLM-powered knowledge extraction CLI (Company Brain / Noledge)*
*Researched: 2026-05-16*
