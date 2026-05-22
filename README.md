# Noledge

Ingests Slack export JSON, extracts implicit process rules using an LLM, detects contradictions between them, and compiles the resolved knowledge into structured Skill JSON files and Markdown wiki pages.

The demo moment: run `conflicts` on a real Slack export and see output like _"you have 3 different refund policies, here they are, with trust scores explaining which one to keep"_.

---

## Requirements

- Python 3.11+
- `ANTHROPIC_API_KEY` in your environment (or a `.env` file) — needed only for `extract` and `compile`

Install dependencies:

```bash
pip install -e .
```

---

## Pipeline

The six commands run in order. Each step reads from the previous step's output directory.

```
ingest → extract → conflicts → compile → lint / query
```

### 1. `ingest`

Parses a Slack channel JSON file into normalized records.

```bash
python -m src.cli ingest \
  --source path/to/channel.json \
  --users  path/to/users.json
```

**Input:** A single channel JSON file from a Slack export (e.g. `general/2024-01-15.json`) and an optional `users.json` to resolve display names and roles.

**What it does:**
- Filters out bot messages, system messages (`channel_join`, `channel_purpose`, etc.), and any message missing a `user` field
- Preserves `thread_broadcast` messages (human replies reposted to channel)
- Assigns `author_role` from `ROLE_MAP` in `src/pipeline/slack_ingestor.py` — currently maps `alice → head_of_support` and `bob → founder`; unmapped users get `None`
- Derives the channel name from the parent directory of the source file

**Output:** `output/raw/slack/processed/{channel}.json` — a JSON array of `RawMessage` records:

```json
{
  "id": "1700000001.000100",
  "thread_id": "1700000001.000100",
  "channel": "general",
  "author_id": "U001",
  "author_name": "alice",
  "author_role": "head_of_support",
  "text": "Refunds over $50 need manager approval.",
  "timestamp": "1700000001.000100",
  "is_thread_reply": false
}
```

---

### 2. `extract`

Sends message chunks to Claude and extracts structured business rules.

```bash
python -m src.cli extract
```

**Input:** All JSON files in `output/raw/slack/processed/`.

**What it does:**
- Groups messages into chunks of up to 20, prioritising thread context (replies grouped with their parent)
- Calls Claude (`claude-sonnet-4-20250514`) with a structured output prompt asking for an `ExtractionBatch`
- Validates that every returned rule's `source_ts` matches a timestamp that exists in the input chunk — rules with hallucinated timestamps are silently dropped with a warning
- Injects the Anthropic client so tests can swap in a `MagicMock` without a live API key

**Output:** `output/extracted/{channel}.json` — a JSON array of `ExtractedRule` records:

```json
{
  "content": "Refunds over $50 need manager approval.",
  "keywords": ["refund", "approval"],
  "scope": "refund_policy",
  "author_id": "U001",
  "author_role": "head_of_support",
  "source_ts": "1700000001.000100",
  "timestamp": "1700000001.000100"
}
```

---

### 3. `conflicts`

Groups extracted rules by shared keywords, scores each one for trust, and flags conflicts that need human review.

```bash
python -m src.cli conflicts
python -m src.cli conflicts --role-config role-weights.json   # optional role overrides
```

**Input:** All JSON files in `output/extracted/`.

**What it does:**
- Groups rules into conflict groups where rules share at least one keyword and the same scope (greedy single-pass assignment)
- For each group, scores every rule candidate using a weighted formula:

  ```
  total_score = (recency × 0.4) + (role_weight × 0.4) + (corroboration × 0.2)
  ```

  - **Recency:** normalised timestamp within the group (newest = 1.0)
  - **Role weight:** `head_of_support` and `founder` → 1.0; other roles → 0.5; unknown → 0.3
  - **Corroboration:** fraction of _other_ candidates in the group that agree with this rule (same keywords); a rule with no peers scores 1.0 — no contradiction means full corroboration
  - Role weights can be overridden per user ID via `--role-config`

- **AUTO_RESOLVED:** top candidate scores above 0.75 → winner selected automatically
- **HUMAN_REQUIRED:** top candidate scores 0.75 or below → printed to terminal, exit code 1

**Output:** A Rich table in the terminal per conflict group. Nothing written to disk.

**Exit codes:**
- `0` — no conflicts, or all conflicts auto-resolved
- `1` — at least one `HUMAN_REQUIRED` conflict (blocks `compile`)

---

### 4. `compile`

Compiles resolved rules into Skill JSON files and Markdown wiki pages.

```bash
python -m src.cli compile
```

**Input:** All JSON files in `output/extracted/`.

**What it does:**
- Re-runs conflict resolution internally (same logic as `conflicts`)
- Exits with code 1 if any `HUMAN_REQUIRED` conflicts exist — you must resolve them first
- Groups winning rules by `scope`
- For each scope, calls Claude to produce a `Skill` object with structured output (Pydantic-validated): name, version, confidence score, summary, decision rules, and source URLs
- Increments the version number if a skill with the same slug already exists in `skills/`
- Writes the Skill JSON to `skills/{slug}.json`
- Calls `WikiWriter` to generate/update three files:
  - `wiki/processes/{slug}.md` — human-readable page for the skill
  - `wiki/index.md` — auto-maintained index of all skills (idempotent, rewrites on each run)
  - `wiki/log.md` — append-only UTC log of every compile run

**Output:**
- `skills/{slug}.json`
- `wiki/processes/{slug}.md`
- `wiki/index.md`
- `wiki/log.md`

---

### 5. `lint`

Validates compiled Skill JSON files against the Pydantic schema.

```bash
python -m src.cli lint
```

Prints a PASS/FAIL table per file. Exits with code 1 if any file fails.

---

### 6. `query`

Searches `skills/` and `wiki/` for a keyword and returns the first matching line per file.

```bash
python -m src.cli query "refund"
python -m src.cli query "manager approval"
```

Case-insensitive. No API key needed.

---

## Running against the test fixture

The repo includes a hand-crafted fixture with a pricing conflict thread, a refund exception thread, and noise messages designed to exercise every part of the pipeline:

```bash
# No API key needed for steps 1, 3, 5, 6
python -m src.cli ingest \
  --source tests/fixtures/sample_slack.json \
  --users  tests/fixtures/users.json

# Needs ANTHROPIC_API_KEY
python -m src.cli extract
python -m src.cli conflicts
python -m src.cli compile

# No API key
python -m src.cli lint
python -m src.cli query "refund"
```

---

## Project structure

```
src/
  cli.py                     # All six commands
  models/
    raw_message.py           # Normalised Slack message
    extracted_rule.py        # LLM-extracted rule with provenance
    conflict.py              # TrustBreakdown, ConflictCandidate, ConflictGroup
    skill.py                 # Compiled output (slug, version, decision_rules, …)
  pipeline/
    base_ingestor.py         # ABC — implement to add new source types
    slack_ingestor.py        # Slack export parser
    rule_extractor.py        # LLM extraction with thread-first chunking
    skill_compiler.py        # LLM compilation with version tracking
  conflict/
    resolver.py              # Trust scoring + auto-resolve / HUMAN_REQUIRED
    role_config.py           # Optional per-user role weight overrides
  storage/
    store.py                 # JSON serialisation for all model types
  wiki/
    writer.py                # Markdown page, index, and log generation

tests/
  fixtures/
    sample_slack.json        # 20-message synthetic Slack export
    users.json               # User ID → display name + role mapping
```

---

## Known limitations (v1.0)

- **Not tested against real Slack exports.** Real export shape varies by plan tier — the ingestor may need adjustment.
- **TRUST_THRESHOLD = 0.75** has no empirical basis. Calibrate against real data.
- **Keyword matching** for conflict grouping is a greedy single-pass heuristic. Suitable for small rule sets; will need a graph-based or embeddings approach at scale.
- **MODEL constant** (`claude-sonnet-4-20250514`) needs migration to `claude-sonnet-4-6` before 2026-06-15.
- Slack exports only — no live API, no other connectors in v1.0.
