# Project Research Summary

**Project:** Noledge (Company Brain)
**Domain:** LLM-powered knowledge extraction CLI — business rule compiler from Slack exports
**Researched:** 2026-05-16
**Confidence:** HIGH (stack), MEDIUM (features, architecture, pitfalls)

## Executive Summary

Noledge is a CLI tool that ingests Slack workspace exports, extracts implicit business rules using Claude, detects contradictions between those rules, and produces structured Skill JSON files and human-readable wiki pages. The dominant architectural pattern for this class of tool is the Karpathy compiler analogy: all LLM work happens at ingest time ("compile time"), not at query time, so that downstream consumers — human reviewers and AI agents alike — receive stable, pre-validated artifacts. Research confirms this pattern is the correct one here. The pipeline is linear (Ingestor → Extractor → Conflict Resolver → Compiler → Wiki Writer), file-persisted between stages, and Pydantic-validated at every LLM boundary. The chosen stack (Python 3.12, Anthropic SDK, Pydantic v2, Typer, Rich, pytest) is sound with three additions: Typer for CLI parsing, python-dotenv for credential management, and uv + ruff as the dev toolchain.

The core value proposition is conflict discovery — surfacing contradictions companies don't know they have. This differentiates Noledge from knowledge bases like Guru/Tettra (which treat conflicts as governance workflow) and Fini (which treats them as a reasoning problem pre-answer). The build must maintain this position: the `conflicts` CLI command is not a reporting nice-to-have, it is the product. Every architectural decision — file-persisted stage handoff, source provenance on every rule, human review checkpoint before compilation — exists to make conflict resolution trustworthy and auditable.

The primary risks are all Phase 1 concerns. LLMs return schema-valid JSON that contains semantically wrong rules (schema compliance is not semantic correctness). Keyword conflict grouping produces both phantom conflicts (same keyword, different scope) and missed conflicts (different keyword, same concept). The Slack export format has three non-obvious traps: thread replies are not in the main message array, bot messages are present and will poison extraction, and the trust score role-weight heuristic silently misfires when user titles are absent or non-standard. All eight critical pitfalls documented in research apply to Phase 1 and have straightforward mitigations — they are engineering discipline problems, not hard technical problems.

---

## Key Findings

### Recommended Stack

The pre-specified stack is fully sound. The only corrections are additions: Typer (no CLI framework was originally specified), python-dotenv (no credential management), and uv + ruff (dev toolchain). The Anthropic SDK's `messages.parse(output_format=YourModel)` with Pydantic v2 handles structured output natively — no third-party library (instructor, LangChain) needed. The model pin `claude-sonnet-4-20250514` is appropriate for Phase 1; flag for update in Phase 2. Use `client.messages.count_tokens()` for token budget checks, not tiktoken (which is an OpenAI tokenizer and gives wrong counts for Claude).

For full details: `.planning/research/STACK.md`

**Core technologies:**
- Python 3.12: Runtime — 3.11 is the floor; 3.12 has measurably faster interpreter
- anthropic>=0.102.0: Claude API client — `messages.parse()` with native Pydantic v2 integration
- pydantic>=2.13.4: Data validation and stage contracts — v2 required for SDK structured output
- typer>=0.25.1: CLI framework — type-hint-driven, integrates with Rich natively
- rich>=15.0.0: Terminal output — progress bars, conflict report tables
- pytest>=9.0.2: Test runner — add pytest-asyncio for Phase 2 async work
- python-dotenv>=1.2.2: API key management — required, load at CLI entrypoint
- uv>=0.11.14 + ruff>=0.15.13: Dev toolchain — single binary each, replaces pip/venv/black/flake8/isort

### Expected Features

Research found no direct competitor doing conflict-first knowledge extraction from Slack exports as a CLI. The MVP is clearly defined: the extraction → conflict detection → structured output pipeline is the core, and everything else is downstream. Embeddings-based grouping, live Slack API, web UI, and multi-tenant auth are all anti-features for Phase 1 — they add infrastructure before the extraction concept is validated.

For full details: `.planning/research/FEATURES.md`

**Must have (table stakes):**
- Slack JSON ingestion with proper thread and bot message handling — the format is tricky; silent failures here corrupt everything downstream
- LLM rule extraction with source provenance on every rule — `source_ts` or `source_message_id` is non-negotiable
- Keyword-based conflict grouping with scope filtering — scope field prevents phantom conflicts
- Trust scoring (recency + role weight + corroboration) with visible score breakdown
- Auto-resolution at 0.75 threshold; human review queue for below-threshold conflicts
- Pydantic-validated Skill JSON output — one file per skill domain
- Wiki Markdown generation — one page per skill with rules, sources, conflict notes
- CLI subcommands: `ingest`, `conflicts`, `lint`, `query` — `conflicts` is the product
- Rich progress output — LLM batch calls are slow; silent progress destroys trust
- Test fixture with pricing conflict, refund exception, and noise — used in CI and demo

**Should have (competitive, add after validation):**
- Conflict queue ranked by impact (number of contradicting sources, keyword frequency)
- Per-conflict resolution notes (human annotation stored alongside skill JSON)
- Conflict report export to Markdown (shareable outside the CLI)

**Defer (v2+):**
- Incremental re-extraction (diff-aware) — requires message ID tracking
- Embeddings-based semantic conflict grouping — requires vector store or API
- Live Slack API ingestion — OAuth, rate limiting, webhooks; triples scope
- MCP server exposure of Skill JSON — agent runtime integration
- Trust model learning from human resolution decisions

### Architecture Approach

The pipeline is a linear sequence of file-persisted stages. Each stage reads typed input from disk, calls the LLM (if needed), validates output through Pydantic, and writes to disk. Stages never call each other directly — the CLI orchestrates and the filesystem is the handoff medium. This makes each stage independently re-runnable and debuggable: if extraction fails, re-run only extraction without re-ingesting. LLM calls are centralized in `llm/client.py`; no pipeline module touches the Anthropic SDK directly. The human review checkpoint — where the CLI halts if any conflict has `resolved_by == null` — is architecturally deliberate and must not be removed or soft-coded away.

For full details: `.planning/research/ARCHITECTURE.md`

**Major components:**
1. Ingestor — parses Slack export JSON, filters bots and system messages, reconstructs thread context, normalizes to RawMessage records
2. Extractor — chunks messages by thread first then by token limit, calls LLM, returns ExtractedRule[] with source provenance and confidence enum
3. Conflict Resolver — keyword groups rules by topic, filters by scope, scores trust, auto-resolves or flags for human review
4. Compiler — converts resolved conflict sets to Skill JSON via LLM call, Pydantic-validates output
5. Wiki Writer — renders Skill JSON to Markdown pages; pure Python, no LLM
6. CLI (Typer) — orchestrates all stages, surfaces human review prompts, provides lint and query commands

**Build order (dependency-driven):**
1. Pydantic models (stage contracts — all other code depends on these)
2. Storage layer (`store.load_json` / `store.save_json`)
3. Ingestor (no LLM dependency — validates real Slack JSON shape first)
4. LLM client wrapper + extraction prompts
5. Extractor
6. Conflict Resolver
7. Partial CLI (`ingest`, `conflicts`) — enables integration testing mid-build
8. Compilation prompts + Compiler
9. Wiki Writer
10. Complete CLI (`lint`, `query`, `compile`, `wiki`)

### Critical Pitfalls

All eight pitfalls in research apply to Phase 1. The five highest-impact ones:

1. **Schema compliance mistaken for semantic correctness** — Claude's structured output guarantees format, not accuracy. Add `source_ts` to every rule schema from day one; test that extracted rules trace back to source message text, not just that they parse as JSON.

2. **Bot and thread messages mishandled in ingestion** — Thread replies are not in the main message array (check `thread_ts != ts`). Bot messages must be filtered by absence of `bot_id` and absence of `subtype`. Both failures poison extraction silently — no errors, just wrong output.

3. **Keyword conflict grouping creating phantom conflicts** — Rules with the same keyword but different scope ("enterprise pricing" vs. "free-tier pricing") are not conflicts; they are specializations. Add a `scope` field to the ExtractedRule schema and filter by scope before flagging.

4. **Trust score role-weight misfiring on missing titles** — Many users have no title or a non-standard title; they silently get `default: 0.3`. Make the role_weight assignment visible in CLI output. Add an operator override config file mapping user IDs to explicit weights.

5. **Context window lost-in-the-middle on large batches** — Even at Phase 1 scale, never pass an entire channel's messages as a single extraction prompt. Chunk at 10-20 messages per call, chunked by thread first then by token count.

---

## Implications for Roadmap

Based on research, a 3-phase structure is recommended. The architecture's built-in build order (models → storage → ingestor → extractor → resolver → compiler → wiki writer → CLI) maps naturally to phases.

### Phase 1: Core Extraction Pipeline

**Rationale:** The full extraction-to-conflict pipeline must be working end-to-end before anything else is worth building. The conflict discovery moment is the product; nothing downstream (wiki, query, lint) has value until conflicts can be reliably detected and surfaced. All eight critical pitfalls are Phase 1 concerns — they cannot be deferred.

**Delivers:** Working CLI that ingests a Slack export, extracts rules with provenance, detects conflicts, scores trust, produces a conflict report with human review checkpoint, and writes Pydantic-validated Skill JSON.

**Addresses (from FEATURES.md):** All P1 features — ingestion, extraction, conflict detection, trust scoring, auto-resolution, Skill JSON, wiki Markdown, all four CLI commands, Rich progress output, test fixture.

**Avoids (from PITFALLS.md):** All eight critical pitfalls — source provenance on all rules, thread reply handling, bot message filtering, scope field on rules, visible score breakdown, 10-20 message chunking, `stop_reason` checking, operator role-weight override config.

**Research flag:** Standard patterns — file-persisted pipeline, Pydantic validation, Typer CLI are all well-documented. No additional phase research needed. The pitfalls checklist is the Phase 1 quality gate.

### Phase 2: Reliability and Adoption

**Rationale:** Once the pipeline works end-to-end with the test fixture, real-world Slack exports will expose edge cases in extraction quality and conflict grouping. Phase 2 hardens these two areas and adds the features that help teams act on the conflict report.

**Delivers:** Conflict queue ranked by impact, per-conflict resolution notes, Markdown conflict report export, async extraction for larger exports, incremental re-extraction (diff-aware), improved conflict grouping.

**Uses (from STACK.md):** AsyncAnthropic client, pytest-asyncio — both already specced for Phase 2. Consider `sentence-transformers` or an embeddings API for semantic conflict grouping if keyword matching proves insufficient in real exports.

**Implements (from ARCHITECTURE.md):** Concurrent chunk processing with semaphore; run ID prefix for artifact directories (prevent overwriting previous runs); embeddings-based grouping swapped into Resolver as an alternative strategy.

**Research flag:** Needs research before planning — embeddings-based conflict grouping has multiple viable approaches (sentence-transformers local, OpenAI embeddings API, Anthropic embeddings) with different cost, latency, and accuracy tradeoffs. Incremental re-extraction requires a message ID tracking scheme that needs design before implementation.

### Phase 3: Platform and Integrations

**Rationale:** Phase 3 requires product-market fit signal from Phase 1/2 before committing. Live Slack API integration triples scope. MCP server exposure targets a specific use case (AI agent runtimes) that needs validated demand.

**Delivers:** Live Slack API ingestion (OAuth, webhooks), MCP server exposure of Skill JSON, multi-source connectors (email, Notion, Zendesk), trust model learning from human decisions.

**Research flag:** Needs research before planning — Live Slack API OAuth flow, MCP server protocol requirements, and multi-source connector parsing are all separate research domains. None of this should be planned without dedicated research.

### Phase Ordering Rationale

- Models and storage come first because every other component is a consumer of these contracts. Schema drift mid-build causes rewrites.
- Ingestor before Extractor because you need real RawMessage data to write good extraction prompts — you cannot write a good extraction prompt without knowing what the input actually looks like.
- Resolver before Compiler because you need to see real conflict structures before writing a compilation prompt that handles them correctly.
- All eight pitfalls are preventable with Phase 1 schema decisions (`source_ts`, `scope`, `confidence` enum, `role_weight` visibility) — these fields are cheap to add upfront and expensive to retrofit after extraction has run against real data.
- CLI wired in two passes: partial CLI after Resolver enables E2E smoke testing mid-build; complete CLI after Compiler and Wiki Writer.

### Research Flags

Phases needing deeper research before planning:
- **Phase 2 (embeddings grouping):** Multiple viable approaches with different tradeoffs — needs dedicated research to pick the right one before implementation begins.
- **Phase 2 (incremental re-extraction):** Requires a message ID tracking and diff scheme design — not trivially obvious; warrants a focused design session.
- **Phase 3 (Live Slack API):** OAuth, webhook, and rate-limit handling are a separate product surface. Needs full research pass.
- **Phase 3 (MCP server):** Protocol requirements and agent runtime consumption patterns need research before committing to implementation.

Phases with standard patterns (research not needed):
- **Phase 1:** File-persisted pipeline, Pydantic validation, Typer + Rich CLI — all well-documented. The pitfalls checklist replaces the need for additional research.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All package versions verified against PyPI/GitHub as of 2026-05-16. SDK structured output verified against official Anthropic docs. |
| Features | MEDIUM | Core categories derived from competitor analysis; no direct competitor exists for this exact tool type. MVP definition is well-grounded but market demand is unvalidated. |
| Architecture | HIGH | Pipeline pattern is well-established; Pydantic validation pattern is official recommendation; file-persisted stage handoff is standard for offline ETL pipelines. |
| Pitfalls | MEDIUM | LLM structured output pitfalls verified against official Anthropic docs and peer-reviewed benchmarks. Slack export format pitfalls verified against official Slack docs. Trust score heuristic pitfalls are training-data-informed with supporting research but single-source in some cases. |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **Trust score threshold calibration:** The 0.75 threshold is a suggested starting point with no empirical basis for this specific domain. Treat it as a tunable parameter from day one; plan to adjust based on manual audit of auto-resolved conflicts during Phase 1 testing.
- **Real Slack export shape validation:** Research documents the official format, but real exports from different Slack plan tiers (free vs. Business+ vs. Enterprise Grid) differ in what data is included. Validate ingestor against at least two real exports before declaring Phase 1 complete.
- **Chunking strategy for thread-heavy channels:** The 10-20 messages-per-chunk guideline works for flat channels. Long threads (50+ replies) require a sub-chunking strategy within the thread — the right boundary is not documented and will need empirical tuning.
- **Extraction prompt quality:** The extraction prompt is the core IP of the tool. Research confirms the anti-patterns (vague conservatism, no grounding instruction) but the specific prompt wording requires iteration against real data. Budget time for prompt engineering in Phase 1.

---

## Sources

### Primary (HIGH confidence)
- Anthropic structured outputs official docs — schema compliance behavior, `stop_reason` handling, schema complexity limits
- Anthropic token counting official docs — `client.messages.count_tokens()` accuracy and cost
- Slack export official docs — `thread_ts` behavior, message subtypes, plan tier limitations
- Pydantic v2 official docs — LLM output validation patterns

### Secondary (MEDIUM confidence)
- anthropic-sdk-python GitHub releases — version verification
- BREX benchmark (arXiv 2505.18542, May 2025) — rule extraction precision/recall pitfalls
- KARMA multi-agent pipeline architecture (OpenReview) — pipeline conflict resolution patterns
- Knowledge Graph Validation with LLMs and Human-in-the-loop (ScienceDirect, peer-reviewed) — human escalation patterns
- NoLiMa benchmark (ICML 2025) — lost-in-the-middle at 32K tokens
- Knowledge Conflicts for LLMs survey (ACL Anthology 2024) — trust scoring and conflict resolution bias
- Karpathy compiler analogy (MindStudio blog) — compile-time vs. query-time intelligence placement
- Fini Labs: AI Knowledge Base conflicting answers (2026) — competitor conflict detection approach
- Typer vs Click 2026 comparison — CLI framework selection rationale
- uv + ruff 2026 toolchain articles — dev toolchain recommendation basis

### Tertiary (LOW confidence)
- Guru/Tettra/Notion competitor comparison sites — feature landscape context only
- Karpathy local knowledge base pattern (single blog post) — philosophy validation only
- Job title classification at scale (RevenueBase, single source) — role-weight heuristic fragility

---
*Research completed: 2026-05-16*
*Ready for roadmap: yes*
