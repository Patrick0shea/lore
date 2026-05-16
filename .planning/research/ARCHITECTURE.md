# Architecture Research

**Domain:** LLM-powered knowledge extraction CLI pipeline
**Researched:** 2026-05-16
**Confidence:** HIGH (architecture derived from well-established patterns, project context is fully specified)

## Standard Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI Layer                                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │  ingest  │  │  extract │  │conflicts │  │  compile │        │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘        │
└───────┼─────────────┼─────────────┼──────────────┼─────────────┘
        │             │             │              │
┌───────┼─────────────┼─────────────┼──────────────┼─────────────┐
│       ↓             ↓             ↓              ↓              │
│   Ingestor      Extractor    Conflict         Compiler          │
│                              Resolver                           │
│  (pure Python)  (LLM call)  (heuristic)     (LLM call)         │
│                                                ↓                │
│                                           Wiki Writer           │
│                                          (pure Python)          │
└─────────────────────────────────────────────────────────────────┘
        │             │             │              │
┌───────┼─────────────┼─────────────┼──────────────┼─────────────┐
│       ↓             ↓             ↓              ↓              │
│  raw_messages/  rules/        conflicts/     skills/            │
│  *.json         *.json         *.json         *.json            │
│                                               wiki/*.md         │
└─────────────────────────────────────────────────────────────────┘
                     Artifact Store (plain JSON + Markdown)
```

### Component Responsibilities

| Component | Responsibility | Inputs | Outputs |
|-----------|----------------|--------|---------|
| Ingestor | Parse Slack export JSON, normalize to RawMessage records | Slack export `.json` files | `raw_messages/*.json` |
| Extractor | LLM call on message chunks, extract decision rules | `raw_messages/*.json` | `rules/*.json` (ExtractedRule[]) |
| Conflict Resolver | Group rules by topic keyword, score trust, auto-resolve or flag | `rules/*.json` | `conflicts/*.json` (Conflict[]) |
| Compiler | LLM call converts resolved rules to Skill JSON, Pydantic-validates | `conflicts/*.json`, `rules/*.json` | `skills/*.json` (Skill[]) |
| Wiki Writer | Renders Skill to Markdown wiki pages | `skills/*.json` | `wiki/*.md` |
| CLI | Orchestrates pipeline stages, surfaces human-review prompts | User commands | Stage outputs + terminal UI |

## Recommended Project Structure

```
src/
├── models/               # Pydantic data models — shared across all stages
│   ├── raw_message.py    # RawMessage
│   ├── extracted_rule.py # ExtractedRule
│   ├── conflict.py       # Conflict
│   └── skill.py          # Skill
├── pipeline/             # One module per pipeline stage
│   ├── ingestor.py       # Slack JSON → RawMessage[]
│   ├── extractor.py      # RawMessage[] → ExtractedRule[] (LLM)
│   ├── resolver.py       # ExtractedRule[] → Conflict[] (heuristic + optional LLM)
│   ├── compiler.py       # Conflict[] → Skill[] (LLM)
│   └── wiki_writer.py    # Skill[] → Markdown
├── llm/                  # LLM client wrapper, prompt templates
│   ├── client.py         # Anthropic SDK wrapper, structured output helper
│   └── prompts/          # Prompt templates as .txt or .py constants
│       ├── extract.py
│       └── compile.py
├── storage/              # Read/write artifacts to filesystem
│   └── store.py          # load_json(), save_json(), list_artifacts()
├── cli.py                # Typer/Click entrypoint, subcommands
└── config.py             # Model pin, thresholds, paths
tests/
├── fixtures/             # Synthetic Slack export with known conflicts
│   └── pricing_conflict/ # pricing conflict + refund exception + noise
├── test_ingestor.py
├── test_extractor.py
├── test_resolver.py
├── test_compiler.py
└── test_wiki_writer.py
output/                   # Runtime artifact directory (gitignored)
├── raw_messages/
├── rules/
├── conflicts/
├── skills/
└── wiki/
```

### Structure Rationale

- **models/:** Shared Pydantic models are the contract between stages. All stages import from here. Never inline schemas in pipeline modules.
- **pipeline/:** One module per stage. Each module takes typed input, returns typed output. No stage knows about another stage's internals.
- **llm/:** LLM calls centralized here. Retry logic, temperature settings, and prompt management live in one place — not scattered across pipeline modules.
- **storage/:** File I/O abstracted so pipeline stages never call `open()` directly. Swap storage backend later without touching pipeline logic.
- **output/:** Runtime artifacts are gitignored. They are not source — they are build products.

## Architectural Patterns

### Pattern 1: File-Persisted Stage Handoff

**What:** Each pipeline stage reads its inputs from disk and writes outputs to disk as JSON. Stages do not call each other directly.

**When to use:** Always — for this project. Makes stages independently runnable, debuggable, and resumable. If extraction fails mid-run, you can re-run just extraction without re-ingesting.

**Trade-offs:** Slight I/O overhead (irrelevant at small scale). Massive win for debuggability and iteration speed.

**Example:**
```python
# extractor.py — reads from disk, writes to disk
def run(input_dir: Path, output_dir: Path) -> list[ExtractedRule]:
    messages = store.load_json(input_dir / "raw_messages.json", list[RawMessage])
    rules = []
    for chunk in chunk_messages(messages):
        rules.extend(llm.extract_rules(chunk))
    store.save_json(output_dir / "rules.json", rules)
    return rules
```

### Pattern 2: Pydantic as Stage Contract

**What:** Every stage boundary is enforced by a Pydantic model. LLM output is parsed and validated against the model before the pipeline continues. Validation failure triggers retry (up to N times) then raises with a structured error.

**When to use:** Every LLM call. Non-negotiable. Without this, silent failures (wrong fields, missing required data) propagate invisibly and corrupt downstream stages.

**Trade-offs:** Slightly more boilerplate. Eliminates an entire class of silent data corruption bugs.

**Example:**
```python
# llm/client.py
def call_structured(prompt: str, schema: type[BaseModel], max_retries: int = 3) -> BaseModel:
    for attempt in range(max_retries):
        response = client.messages.create(
            model=MODEL_PIN,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        try:
            return schema.model_validate_json(response.content[0].text)
        except ValidationError as e:
            if attempt == max_retries - 1:
                raise LLMValidationError(f"Failed after {max_retries} retries: {e}")
            # Optionally feed error back to LLM on retry
```

### Pattern 3: Trust-Scored Conflict Resolution with Human Escalation

**What:** Conflict resolver scores each rule candidate by trust heuristics (author_role weight, recency, message thread depth). If top candidate exceeds threshold (0.75), auto-resolve. If not, write to conflict file with `resolved_by: null` and halt for human review via CLI `conflicts` command.

**When to use:** Conflict Resolver stage. This is the core value proposition — do not simplify it away.

**Trade-offs:** Human-in-the-loop creates a blocking step. This is intentional — unresolved conflicts should not silently flow into the compiled output.

**Example:**
```python
# resolver.py
def resolve(conflict: Conflict) -> Conflict:
    scored = score_candidates(conflict.candidates)  # returns sorted list
    top_score = scored[0].trust_score
    if top_score >= TRUST_THRESHOLD:
        conflict.resolution = scored[0].description
        conflict.resolved_by = "auto"
    else:
        conflict.resolution = None
        conflict.resolved_by = None  # signals human review needed
    return conflict
```

### Pattern 4: Karpathy Compiler Analogy — Move Intelligence Earlier

**What:** All LLM processing happens at ingest time (compile time), not at query time. The output artifacts (Skill JSON + wiki) are the "compiled" form — pre-processed, structured, and ready for an agent or human to consume without further reasoning.

**When to use:** This is the foundational philosophy of the entire pipeline. Resist the urge to defer structuring to query time.

**Trade-offs:** Higher upfront processing cost (API calls on ingest). Zero query-time latency. Artifacts are stable and auditable.

## Data Flow

### Full Pipeline Flow

```
Slack export .json files
    ↓
[Ingestor] — pure Python parsing, zero LLM calls
    ↓
raw_messages/*.json  (RawMessage[])
    ↓
[Extractor] — LLM call per chunk (temperature=0, Pydantic-validated)
    ↓
rules/*.json  (ExtractedRule[])
    ↓
[Conflict Resolver] — keyword grouping → trust scoring → auto-resolve or flag
    ↓
conflicts/*.json  (Conflict[])
    ↓  ← human review step if any conflict.resolved_by == null
[Compiler] — LLM call per resolved rule group (Pydantic-validated)
    ↓
skills/*.json  (Skill[])
    ↓
[Wiki Writer] — pure Python Markdown rendering
    ↓
wiki/*.md
```

### Human Review Insertion Point

```
conflicts/*.json
    ↓
CLI: `brain conflicts`  → displays unresolved conflicts with candidates + trust scores
User selects resolution → updates conflicts/*.json (resolved_by: "human")
    ↓
[Compiler] — reads only resolved conflicts (resolved_by != null)
```

### Key Data Flows

1. **Ingestor → Extractor:** RawMessage records include `author_role` and `thread_id` — these are used by Extractor to weight confidence and by Resolver to compute trust scores. Do not strip them at normalization.

2. **Extractor → Resolver:** ExtractedRule includes `source_messages` (list of RawMessage IDs). Resolver uses this to trace which messages back a rule, and Compiler embeds this in Skill.sources for full provenance.

3. **Resolver → Compiler:** Conflict record carries both `candidates` (all competing rules) and `resolution` (the chosen one). Compiler uses `resolution` as the authoritative rule text but persists `candidates` in the Skill for transparency.

4. **Compiler → Wiki Writer:** Skill.decision_tree is the structured representation. Wiki Writer renders it as human-readable Markdown. The Skill JSON is the ground truth; Markdown is a derived artifact.

## Suggested Build Order

Build in dependency order. Never build a consumer before its producer is stable.

| Phase | Component | Rationale |
|-------|-----------|-----------|
| 1 | `models/` (all Pydantic models) | All stages depend on these contracts. Define them first. |
| 2 | `storage/store.py` | Stages need to read/write before anything else runs. |
| 3 | `pipeline/ingestor.py` | No LLM dependency — pure parsing. Validates real Slack JSON shape. |
| 4 | `llm/client.py` + `prompts/extract.py` | LLM wrapper before any LLM-dependent stage. |
| 5 | `pipeline/extractor.py` | Depends on models, storage, LLM client. |
| 6 | `pipeline/resolver.py` | Depends on extractor output. Pure Python heuristic — no LLM needed. |
| 7 | `cli.py` (partial) | Wire `ingest`, `extract`, `conflicts` commands. Enables integration testing. |
| 8 | `prompts/compile.py` + `pipeline/compiler.py` | Depends on resolved conflicts. |
| 9 | `pipeline/wiki_writer.py` | Depends on Skill output. |
| 10 | `cli.py` (complete) | Add `compile`, `wiki`, `lint` commands. |

**Why this order matters:**
- Models first prevents mid-build schema drift — if ExtractedRule changes shape after Extractor is built, you have a rewrite.
- Ingestor before Extractor because you need real RawMessage data to write good extraction prompts.
- Resolver before Compiler because you need to see what conflicts look like in practice before writing a compilation prompt that handles them.
- CLI wired in two passes: partial CLI enables E2E smoke testing mid-build; defer wiki/compile commands until their stages are stable.

## Anti-Patterns

### Anti-Pattern 1: Stages Calling Each Other Directly

**What people do:** `extractor.run()` calls `ingestor.run()` internally.
**Why it's wrong:** Couples stages — you can't re-run extraction without re-ingesting. Debugging requires running the whole pipeline. Breaks the checkpoint model.
**Do this instead:** Stages read from disk, write to disk. CLI orchestrates. Each stage is independently re-runnable.

### Anti-Pattern 2: LLM Output Used Without Validation

**What people do:** `json.loads(response.content[0].text)` used directly as a dict.
**Why it's wrong:** LLMs hallucinate field names, omit required fields, return markdown fences around JSON. Silent failures flow downstream and produce corrupt Skill files.
**Do this instead:** Always validate through Pydantic. Always retry on ValidationError. Always log the raw response on failure.

### Anti-Pattern 3: Skipping the Human Review Checkpoint

**What people do:** Auto-resolve all conflicts regardless of trust score, or discard low-confidence ones silently.
**Why it's wrong:** The conflict surfacing is the product's core value. Silently discarding conflicts is the opposite of the value proposition. Auto-resolving everything defeats the purpose.
**Do this instead:** Hard stop when `conflict.resolved_by == null`. The `conflicts` CLI command is not optional — it is the product.

### Anti-Pattern 4: Mutable Artifact Files

**What people do:** Each pipeline run overwrites previous `rules.json` / `conflicts.json`.
**Why it's wrong:** You lose the ability to compare runs, debug regressions, or show a human "here's what changed."
**Do this instead:** Timestamp artifact directories or use a run ID prefix. Keep previous runs. Storage is cheap; debugging time is not.

### Anti-Pattern 5: Chunking Messages Before Understanding Thread Context

**What people do:** Chunk Slack messages by fixed token count before sending to Extractor.
**Why it's wrong:** Slack threads are the unit of context. A reply in a thread often reverses or qualifies the parent message. Splitting a thread mid-conversation produces rules without the context that would flag them as superseded.
**Do this instead:** Chunk by thread_id first, then by token limit within a thread. Keep thread structure visible to the LLM.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Anthropic API | Direct SDK call via `llm/client.py` | Pin model: `claude-sonnet-4-20250514`. Set temperature=0 for extraction/compilation. Handle 429 rate limits with exponential backoff. |
| Slack Export | File read only — no live API | Exports are zip files containing JSON. Ingestor unpacks and normalizes. No auth needed. |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| CLI → Pipeline stages | Direct function call + return value | CLI owns orchestration. Stages do not call each other. |
| Pipeline stages ↔ Storage | `store.load_json()` / `store.save_json()` | All file I/O goes through `storage/store.py`. Never `open()` in pipeline modules. |
| Pipeline stages → LLM | `llm/client.py` only | No direct Anthropic SDK calls in pipeline modules. All LLM calls go through the client wrapper. |
| Extractor / Compiler → Models | Pydantic `model_validate_json()` | Validation is the contract. If it fails, the stage fails loudly — not silently. |

## Scaling Considerations

This is a Phase 1 CLI tool for small Slack exports (hundreds of messages). Scaling is explicitly out of scope.

| Concern | At current scale (100s of messages) | If scale increases later |
|---------|--------------------------------------|--------------------------|
| LLM API calls | Sequential is fine — no batching needed | Add concurrent chunk processing with semaphore |
| Conflict grouping | Keyword match is fast | Upgrade to embeddings similarity (already flagged as TODO) |
| Storage | Flat JSON files are fine | Consider SQLite if artifacts grow past ~10MB |
| Trust model | Static heuristic is fine | Move to learned model once real feedback data exists |

## Sources

- [Karpathy LLM Knowledge Base Compiler Analogy — MindStudio](https://www.mindstudio.ai/blog/karpathy-llm-knowledge-base-architecture-compiler-analogy) — MEDIUM confidence (blog synthesis of Karpathy's ideas)
- [LLM Document Intelligence Pipeline — Virtido](https://virtido.com/blog/document-intelligence-llm-extraction-guide) — MEDIUM confidence (practitioner blog, recent)
- [Pydantic for LLM Output Validation — official Pydantic docs](https://pydantic.dev/articles/llm-intro) — HIGH confidence (official source)
- [Idempotent AI Agent Retry-Safe Patterns — BuildMVPFast](https://www.buildmvpfast.com/blog/idempotent-ai-agent-retry-safe-patterns-production-workflow-2026) — MEDIUM confidence (practitioner blog, 2026)
- [LLM-Based Extraction Pipeline — Emergent Mind](https://www.emergentmind.com/topics/llm-based-extraction-pipeline) — MEDIUM confidence (aggregated research summaries)
- [KARMA Multi-Agent Pipeline Architecture — OpenReview](https://openreview.net/pdf?id=k0wyi4cOGy) — MEDIUM confidence (research paper, peer-reviewed)
- [Knowledge Graph Validation with LLMs and Human-in-the-loop — ScienceDirect](https://www.sciencedirect.com/science/article/pii/S030645732500086X) — HIGH confidence (peer-reviewed)

---
*Architecture research for: LLM-powered knowledge extraction CLI pipeline (Company Brain / Noledge)*
*Researched: 2026-05-16*
