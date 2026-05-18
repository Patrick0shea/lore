# Phase 2: Extraction and Conflict Core - Research

**Researched:** 2026-05-17
**Domain:** LLM rule extraction, conflict detection, trust scoring, Anthropic Python SDK structured outputs, Rich CLI display, pytest mocking strategy
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXTR-01 | System uses LLM to extract decision rules, pricing rules, exceptions, and escalation paths from message chunks; returns empty array when no rules exist | `client.messages.parse()` with Pydantic output model; system prompt engineering for rule detection vs. noise; temperature=0 for determinism |
| EXTR-02 | Messages are chunked by thread first, then by token count (10-20 messages per LLM call) to prevent lost-in-the-middle failures | `client.messages.count_tokens()` for pre-call token estimation; thread grouping via `thread_id` field already on RawMessage |
| EXTR-03 | Every ExtractedRule includes source provenance (source_ts field) linking back to the originating message | Pydantic field `source_ts: str` on ExtractedRule; LLM instructed to copy `ts` values verbatim from message input |
| EXTR-04 | ExtractedRule includes a scope field (e.g. "enterprise pricing", "free-tier refunds") to prevent phantom conflicts from same-keyword different-scope grouping | Pydantic field `scope: str` on ExtractedRule; LLM prompted to infer scope from message context; conflict grouper checks scope equality before flagging |
| CONFL-01 | System groups extracted rules by keyword topic to identify potential conflicts | Pure Python keyword intersection: extract `keywords: list[str]` from ExtractedRule; group by keyword overlap using `defaultdict(list)` |
| CONFL-02 | System computes trust score per conflicting rule: score = (recency × 0.4) + (role_weight × 0.4) + (corroboration × 0.2) with role_weights {founder: 1.0, head_of: 0.8, manager: 0.6, lead: 0.5, default: 0.3} | All inputs available on RawMessage (timestamp for recency, author_role for role_weight); corroboration = count of messages with same keywords; normalization strategy documented in Architecture Patterns |
| CONFL-03 | CLI conflict report displays trust score breakdown (recency component, role component, corroboration component) for each candidate rule | Rich `Table` with columns per component; `Panel` wrapper per conflict group; `console.print()` with markup styles |
| CONFL-04 | Operator can provide a config file mapping Slack user IDs to explicit role weights, overriding the title-based heuristic | Plain JSON config file read with `json.loads(Path.read_text())`; Pydantic model for validation; passed as `role_overrides: dict[str, float]` parameter to scorer |
| CONFL-05 | System auto-resolves conflicts where highest-scoring candidate exceeds 0.75; flags remaining conflicts as HUMAN_REQUIRED and prints to CLI | `ConflictGroup.resolution_status: Literal["AUTO_RESOLVED", "HUMAN_REQUIRED"]`; threshold constant `TRUST_THRESHOLD = 0.75` in resolver module |
| CLI-01 | User can run `python -m src.cli ingest --source <path>` to parse a Slack export and produce normalized records | Already implemented in Phase 1; no changes needed |
| CLI-02 | User can run `python -m src.cli conflicts` to view all unresolved conflicts, see trust score breakdowns, and identify HUMAN_REQUIRED items | New `conflicts` Typer subcommand; reads extracted rules from storage; runs conflict resolution; prints Rich table |
| TEST-04 | test_extractor.py passes: extracts at least one rule from the fixture, returns empty array for noise messages | `unittest.mock.patch` to replace `anthropic.Anthropic` with deterministic fixture responses; no live API calls in tests |
| TEST-05 | test_conflict_resolver.py passes: detects the pricing conflict, applies trust scoring, auto-resolves or flags correctly based on score vs. 0.75 threshold | Pure Python resolver — no mocking needed; uses fixture-derived ExtractedRule objects directly |
</phase_requirements>

---

## Summary

Phase 2 adds the two core subsystems that make Noledge valuable: LLM-based rule extraction and conflict detection with trust scoring. The extraction layer calls `claude-sonnet-4-20250514` to identify actionable rules from message chunks, returning structured Pydantic objects. The conflict layer is pure Python — no LLM required — grouping rules by keyword overlap and computing a weighted trust score from three normalised components.

**Critical model deprecation warning:** `claude-sonnet-4-20250514` (the pinned model from prior decisions) is deprecated as of the Anthropic model page and will be retired on June 15, 2026. The current stable equivalent is `claude-sonnet-4-6`. The phase must use the pinned model ID verbatim as decided, but the planner should add a TODO comment in the model constant noting the retirement date so it is not forgotten.

The Anthropic Python SDK (>=0.102.0, already in pyproject.toml) provides `client.messages.parse()` which accepts a Pydantic `BaseModel` as `output_format` and returns `response.parsed_output` typed to that model — no beta headers, no manual JSON parsing. Token counting via `client.messages.count_tokens()` is free and lets the chunker verify batch size before each LLM call. The conflict resolver and trust scorer are self-contained modules with no external dependencies beyond Pydantic, making them trivially testable without mocking.

**Primary recommendation:** Build in this order: (1) Pydantic models `ExtractedRule` and `ConflictGroup`, (2) `RuleExtractor` using `messages.parse()`, (3) `ConflictResolver` with trust scoring, (4) storage helpers for extracted rules, (5) `conflicts` CLI command with Rich display. Test the extractor with mocked Anthropic client; test the resolver with hardcoded `ExtractedRule` fixtures.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| anthropic | `>=0.102.0` | LLM extraction via `messages.parse()` | Already in pyproject.toml; provides native structured output support |
| pydantic | `>=2.13.4` | `ExtractedRule`, `ConflictGroup`, config file models | Already in project; v2 required for `model_validate_json()` and JSON schema generation |
| rich | `>=15.0.0` | Conflict report: `Table`, `Panel`, styled markup | Already in project; Phase 1 established the pattern |
| typer | `>=0.25.1` | `conflicts` CLI subcommand | Already in project; existing `ingest` command as template |

### No New Dependencies Required
All libraries needed for Phase 2 are already declared in `pyproject.toml`. No `pip install` changes needed.

**Installation:** (nothing new)
```bash
# All dependencies already present from Phase 1
pip install -e ".[dev]"
```

---

## Architecture Patterns

### Recommended Project Structure additions
```
src/
├── models/
│   ├── raw_message.py        # Phase 1 — unchanged
│   ├── extracted_rule.py     # NEW: ExtractedRule, ExtractionBatch
│   └── conflict.py           # NEW: ConflictGroup, TrustBreakdown
├── pipeline/
│   ├── base_ingestor.py      # Phase 1 — unchanged
│   ├── slack_ingestor.py     # Phase 1 — unchanged
│   └── rule_extractor.py     # NEW: RuleExtractor class
├── conflict/
│   └── resolver.py           # NEW: ConflictResolver, trust scoring
├── storage/
│   └── store.py              # Phase 1 — extended with save/load for extracted rules
└── cli.py                    # Extended: add conflicts subcommand

output/
└── extracted/                # NEW: extracted rules JSON files
    └── {source_stem}.json

tests/
├── fixtures/
│   └── sample_slack.json     # Phase 1 — unchanged
├── test_ingestor.py          # Phase 1 — unchanged
├── test_extractor.py         # NEW
└── test_conflict_resolver.py # NEW
```

### Pattern 1: Pydantic Models for LLM Output

Define the LLM output schema as a Pydantic model. The SDK transforms it to JSON Schema automatically.

```python
# src/models/extracted_rule.py
from __future__ import annotations
from pydantic import BaseModel, ConfigDict


class ExtractedRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str          # The rule as a human-readable sentence
    keywords: list[str]   # 2-5 topic keywords for conflict grouping
    scope: str            # Domain: "enterprise pricing", "free-tier refunds", etc.
    source_ts: str        # Slack ts of the originating message — provenance link
    author_id: str        # Slack user ID — for trust scoring
    author_role: str | None  # From RawMessage.author_role
    channel: str          # Source channel name
    timestamp: float      # Unix timestamp — for recency scoring


class ExtractionBatch(BaseModel):
    """Wrapper returned by LLM for a single chunk of messages."""
    model_config = ConfigDict(extra="forbid")

    rules: list[ExtractedRule]  # Empty list when no rules found — satisfies EXTR-01
```

```python
# src/models/conflict.py
from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, ConfigDict


class TrustBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recency_component: float    # Recency × 0.4
    role_component: float       # Role weight × 0.4
    corroboration_component: float  # Corroboration × 0.2
    total_score: float          # Sum of all three components


class ConflictCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule: ExtractedRule
    trust: TrustBreakdown


class ConflictGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic_keyword: str          # The keyword that triggered grouping
    candidates: list[ConflictCandidate]
    resolution_status: Literal["AUTO_RESOLVED", "HUMAN_REQUIRED"]
    winning_rule: ExtractedRule | None  # Set when AUTO_RESOLVED
```

### Pattern 2: LLM Extraction with messages.parse()

Use `client.messages.parse()` — the SDK handles schema transformation, validation, and deserialization automatically.

```python
# src/pipeline/rule_extractor.py
# Source: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
from __future__ import annotations
import anthropic
from src.models.extracted_rule import ExtractionBatch, ExtractedRule
from src.models.raw_message import RawMessage

MODEL = "claude-sonnet-4-20250514"  # TODO: deprecated, retirement June 15 2026 — migrate to claude-sonnet-4-6

SYSTEM_PROMPT = """You extract decision rules from team Slack messages.

A rule is a statement about HOW the team operates: pricing, refund policies, SLAs,
escalation paths, exceptions, or process decisions. NOT social chat, greetings, or
general discussion.

Return rules as a JSON array. If no rules exist, return an empty array.

For each rule:
- content: the rule as a complete, self-contained sentence
- keywords: 2-5 lowercase topic words (e.g. ["pricing", "enterprise"])
- scope: the specific domain (e.g. "enterprise pricing", "annual customer refunds")
- source_ts: copy the ts value from the message that stated this rule
- author_id: copy the user value from the source message
- author_role: copy the author_role value if provided, else null
- channel: copy the channel value from the messages
- timestamp: copy the ts value as a float

Only extract what is explicitly stated. Do not infer or hallucinate."""


class RuleExtractor:
    def __init__(self, client: anthropic.Anthropic) -> None:
        self._client = client

    def extract(self, messages: list[RawMessage]) -> list[ExtractedRule]:
        """Extract rules from a chunk of messages. Returns empty list for noise."""
        user_content = self._format_messages(messages)
        response = self._client.messages.parse(
            model=MODEL,
            max_tokens=2048,
            temperature=0,  # Determinism for extraction
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
            output_format=ExtractionBatch,
        )
        return response.parsed_output.rules

    def _format_messages(self, messages: list[RawMessage]) -> str:
        lines = []
        for msg in messages:
            lines.append(
                f"[ts={msg.message_id}] [user={msg.author_id}] "
                f"[author_role={msg.author_role}] [channel={msg.channel}]\n{msg.text}"
            )
        return "\n\n".join(lines)
```

### Pattern 3: Thread-First Chunking

Group messages by `thread_id`, then batch threads into chunks of 10-20 messages, verifying token count before each call.

```python
# src/pipeline/rule_extractor.py (chunking logic)
# Source: https://platform.claude.com/docs/en/build-with-claude/token-counting
from collections import defaultdict

TOKEN_LIMIT_PER_CHUNK = 4000   # Conservative limit leaving room for response
MIN_MESSAGES_PER_CHUNK = 10
MAX_MESSAGES_PER_CHUNK = 20


def chunk_by_thread(messages: list[RawMessage]) -> list[list[RawMessage]]:
    """Group messages by thread_id first, then batch into token-safe chunks."""
    # Step 1: Group by thread
    threads: dict[str, list[RawMessage]] = defaultdict(list)
    for msg in messages:
        threads[msg.thread_id].append(msg)

    # Step 2: Pack threads into chunks up to MAX_MESSAGES_PER_CHUNK
    chunks: list[list[RawMessage]] = []
    current: list[RawMessage] = []

    for thread_msgs in threads.values():
        if len(current) + len(thread_msgs) > MAX_MESSAGES_PER_CHUNK and current:
            chunks.append(current)
            current = []
        current.extend(thread_msgs)

    if current:
        chunks.append(current)

    return chunks


def count_tokens_for_chunk(
    client: anthropic.Anthropic,
    messages: list[RawMessage],
    system: str,
) -> int:
    """Use Anthropic token counting API to verify chunk size before extraction."""
    formatted = _format_messages(messages)  # same helper as extractor
    response = client.messages.count_tokens(
        model=MODEL,
        system=system,
        messages=[{"role": "user", "content": formatted}],
    )
    return response.input_tokens
```

### Pattern 4: Trust Score Computation

All three components must be normalised to [0, 1] before applying weights. The formula is deterministic and requires no LLM calls.

```python
# src/conflict/resolver.py
from __future__ import annotations
import math
from src.models.extracted_rule import ExtractedRule
from src.models.conflict import TrustBreakdown

ROLE_WEIGHTS: dict[str, float] = {
    "founder": 1.0,
    "head_of": 0.8,     # matches roles like "head_of_support"
    "manager": 0.6,
    "lead": 0.5,
    "default": 0.3,
}

TRUST_THRESHOLD = 0.75  # CONFL-05: auto-resolve above this


def _role_weight(author_role: str | None) -> float:
    """Map author_role string to weight. Prefix-match for compound roles."""
    if author_role is None:
        return ROLE_WEIGHTS["default"]
    for key in ("founder", "head_of", "manager", "lead"):
        if key in author_role.lower():
            return ROLE_WEIGHTS[key]
    return ROLE_WEIGHTS["default"]


def _recency_score(timestamp: float, all_timestamps: list[float]) -> float:
    """Normalise timestamp to [0, 1]. Most recent = 1.0."""
    if len(all_timestamps) <= 1:
        return 1.0
    min_ts = min(all_timestamps)
    max_ts = max(all_timestamps)
    if max_ts == min_ts:
        return 1.0
    return (timestamp - min_ts) / (max_ts - min_ts)


def _corroboration_score(rule: ExtractedRule, all_rules: list[ExtractedRule]) -> float:
    """Fraction of other rules sharing at least one keyword with this rule.
    Normalised to [0, 1] via count / (total - 1)."""
    if len(all_rules) <= 1:
        return 1.0
    rule_kws = set(k.lower() for k in rule.keywords)
    matches = sum(
        1 for r in all_rules
        if r is not rule and bool(set(k.lower() for k in r.keywords) & rule_kws)
    )
    return matches / (len(all_rules) - 1)


def compute_trust(
    rule: ExtractedRule,
    all_rules_in_group: list[ExtractedRule],
) -> TrustBreakdown:
    timestamps = [r.timestamp for r in all_rules_in_group]
    recency = _recency_score(rule.timestamp, timestamps)
    role = _role_weight(rule.author_role)
    corroboration = _corroboration_score(rule, all_rules_in_group)

    recency_component = recency * 0.4
    role_component = role * 0.4
    corroboration_component = corroboration * 0.2
    total = recency_component + role_component + corroboration_component

    return TrustBreakdown(
        recency_component=round(recency_component, 4),
        role_component=round(role_component, 4),
        corroboration_component=round(corroboration_component, 4),
        total_score=round(total, 4),
    )
```

### Pattern 5: Keyword-Based Conflict Grouping with Scope Guard

Group by keyword intersection. Before flagging as a conflict, verify that both rules share the same scope to avoid false positives (EXTR-04).

```python
# src/conflict/resolver.py (grouping logic)
from collections import defaultdict
from src.models.extracted_rule import ExtractedRule
from src.models.conflict import ConflictGroup, ConflictCandidate

def group_by_keyword(rules: list[ExtractedRule]) -> list[list[ExtractedRule]]:
    """Return groups of rules that share at least one keyword AND the same scope."""
    groups: list[list[ExtractedRule]] = []
    assigned: set[int] = set()

    for i, rule_a in enumerate(rules):
        if i in assigned:
            continue
        group = [rule_a]
        assigned.add(i)
        kws_a = set(k.lower() for k in rule_a.keywords)

        for j, rule_b in enumerate(rules):
            if j <= i or j in assigned:
                continue
            kws_b = set(k.lower() for k in rule_b.keywords)
            # Must share keyword AND scope to avoid phantom conflicts (EXTR-04)
            if kws_a & kws_b and rule_a.scope == rule_b.scope:
                group.append(rule_b)
                assigned.add(j)

        if len(group) > 1:
            groups.append(group)

    return groups
```

### Pattern 6: Role Override Config (CONFL-04)

Plain JSON file. Pydantic validates it on load.

```python
# src/conflict/role_config.py
from __future__ import annotations
import json
from pathlib import Path
from pydantic import BaseModel, ConfigDict


class RoleConfig(BaseModel):
    """Maps Slack user IDs to explicit role weights [0.0, 1.0]."""
    model_config = ConfigDict(extra="forbid")

    role_weights: dict[str, float]  # {"U001": 0.9, "U002": 0.4}


def load_role_config(path: Path) -> RoleConfig:
    """Load role override JSON. Validates via Pydantic on load."""
    return RoleConfig.model_validate_json(path.read_text(encoding="utf-8"))
```

Example config file at `role_config.json`:
```json
{
  "role_weights": {
    "U001": 0.9,
    "U002": 0.4
  }
}
```

### Pattern 7: Rich CLI Conflict Display

Use `Table` inside a `Panel` per conflict group. Highlight `HUMAN_REQUIRED` in red, `AUTO_RESOLVED` in green.

```python
# src/cli.py — conflicts command (sketch)
# Source: https://rich.readthedocs.io/en/latest/tables.html
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()

def render_conflict_group(group: ConflictGroup) -> None:
    status_style = "red" if group.resolution_status == "HUMAN_REQUIRED" else "green"
    title = (
        f"Conflict: [bold]{group.topic_keyword}[/bold] — "
        f"[{status_style}]{group.resolution_status}[/{status_style}]"
    )

    table = Table(show_header=True, show_lines=True)
    table.add_column("Rule", style="white")
    table.add_column("Author", style="cyan")
    table.add_column("Recency", justify="right", style="yellow")
    table.add_column("Role", justify="right", style="yellow")
    table.add_column("Corroboration", justify="right", style="yellow")
    table.add_column("Total Score", justify="right", style="bold magenta")

    for candidate in group.candidates:
        rule = candidate.rule
        trust = candidate.trust
        table.add_row(
            rule.content,
            f"{rule.author_id} ({rule.author_role or 'unknown'})",
            f"{trust.recency_component:.3f}",
            f"{trust.role_component:.3f}",
            f"{trust.corroboration_component:.3f}",
            f"{trust.total_score:.3f}",
        )

    console.print(Panel(table, title=title))
```

### Pattern 8: Storage for Extracted Rules

Extend `src/storage/store.py` with save/load for `ExtractedRule` lists. Follow the same pattern as `save_messages` / `load_messages`.

```python
# src/storage/store.py — additions
from src.models.extracted_rule import ExtractedRule

def save_rules(rules: list[ExtractedRule], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    json_array = "[" + ",".join(r.model_dump_json() for r in rules) + "]"
    path.write_text(json_array, encoding="utf-8")

def load_rules(path: Path) -> list[ExtractedRule]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [ExtractedRule.model_validate(item) for item in raw]
```

Output path convention: `output/extracted/{source_stem}.json`

### Pattern 9: Testing LLM Extraction Without Live API

Use `unittest.mock.patch` to replace `anthropic.Anthropic` with a mock that returns deterministic responses. Construct a mock `parsed_output` that matches `ExtractionBatch`.

```python
# tests/test_extractor.py
from unittest.mock import MagicMock, patch
from src.pipeline.rule_extractor import RuleExtractor
from src.models.extracted_rule import ExtractionBatch, ExtractedRule


def make_mock_client(rules: list[ExtractedRule]) -> MagicMock:
    """Return a mock Anthropic client whose messages.parse() returns a fixed batch."""
    mock_response = MagicMock()
    mock_response.parsed_output = ExtractionBatch(rules=rules)

    mock_messages = MagicMock()
    mock_messages.parse.return_value = mock_response

    mock_client = MagicMock()
    mock_client.messages = mock_messages
    return mock_client


class TestRuleExtractor:
    def test_extracts_at_least_one_rule_from_pricing_messages(self, sample_slack_messages):
        # Build expected rule from fixture data
        expected_rule = ExtractedRule(
            content="Enterprise plan is $500/month",
            keywords=["pricing", "enterprise"],
            scope="enterprise pricing",
            source_ts="1700000001.000100",
            author_id="U001",
            author_role="head_of_support",
            channel="sample_slack",
            timestamp=1700000001.0001,
        )
        mock_client = make_mock_client([expected_rule])
        extractor = RuleExtractor(client=mock_client)

        # Use messages known to contain pricing rules (from fixture)
        rules = extractor.extract(sample_slack_messages[:5])

        assert len(rules) >= 1
        mock_client.messages.parse.assert_called_once()

    def test_returns_empty_for_noise_messages(self, noise_messages):
        mock_client = make_mock_client([])  # LLM returns empty array
        extractor = RuleExtractor(client=mock_client)

        rules = extractor.extract(noise_messages)

        assert rules == []
```

### Anti-Patterns to Avoid

- **Scope-blind keyword grouping:** Grouping rules that share the keyword "refund" across completely different scopes (enterprise vs. free-tier) creates phantom conflicts. Always require `scope` equality before grouping.
- **Normalizing trust components independently of the group:** Recency scores must be computed relative to all timestamps in the conflict group, not globally. Compute them lazily at resolution time, not at extraction time.
- **Calling `messages.create()` instead of `messages.parse()`:** `create()` returns raw text; `parse()` returns a typed Pydantic object. Use `parse()` for all structured extraction to avoid manual JSON parsing and validation.
- **Temperature > 0 for extraction:** Even temperature=0.2 introduces output format variability. Set `temperature=0` for all extraction calls.
- **Chunking by message count without token verification:** 20 long Slack messages can exceed 4,000 tokens easily. Use `count_tokens()` as a pre-flight check when messages are unusually long.
- **Storing role weights in ExtractedRule:** Role weight is a scoring concern, not a data concern. Keep `author_role: str | None` on `ExtractedRule` and compute weight in the resolver using the role_weights dict.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| JSON schema from Pydantic model | Manual `dict` schema construction | `messages.parse(output_format=MyModel)` | SDK handles schema transformation, validation, and deserialization |
| Token counting | Estimate-based character/word counting | `client.messages.count_tokens()` | Native API, free, returns exact token count for the actual model |
| JSON serialization of Pydantic objects | `json.dumps(obj.dict())` | `obj.model_dump_json()` | Pydantic v2 serialization preserves types, handles nested models |
| Rich terminal formatting | ANSI escape code strings | `rich.table.Table`, `rich.panel.Panel` | Auto-wraps to terminal width, handles Unicode, already a dependency |
| Config file validation | Manual key checking | `RoleConfig.model_validate_json()` | Type-safe, gives clean error messages, zero extra code |

**Key insight:** The Anthropic SDK's `messages.parse()` eliminates the entire class of JSON parsing bugs that plagued prompt-only LLM integration. The trust scorer and conflict grouper are pure Python — resist the temptation to use the LLM for these computational tasks.

---

## Common Pitfalls

### Pitfall 1: Model Deprecation
**What goes wrong:** `claude-sonnet-4-20250514` is deprecated and will be retired June 15, 2026. Tests or production calls will start failing after that date.
**Why it happens:** Prior decisions pinned this model ID before it was deprecated.
**How to avoid:** Define the model as a named constant (`MODEL = "claude-sonnet-4-20250514"`) with a `# TODO: migrate to claude-sonnet-4-6 before 2026-06-15` comment. The constant lives in one place so migration is a one-line change.
**Warning signs:** HTTP 400 or 404 responses from the Anthropic API after June 2026.

### Pitfall 2: Scope Field Not Propagated to Conflict Grouper
**What goes wrong:** Extractor produces `scope` on `ExtractedRule`, but grouper ignores it and groups by keyword alone. The fixture contains "enterprise pricing" and "refund policy" both using the word "pricing" — without scope checking this creates a false conflict.
**Why it happens:** Scope guard is easy to forget when implementing the grouping loop.
**How to avoid:** Grouper code explicitly checks `rule_a.scope == rule_b.scope` before adding to the same conflict group. TEST-05 will catch this if the fixture is exercised correctly.
**Warning signs:** Conflict report shows groups combining rules from unrelated domains.

### Pitfall 3: Trust Score Components Not Normalised
**What goes wrong:** Recency score is computed as raw Unix timestamp difference, producing components >> 1.0 and making the total score meaningless.
**Why it happens:** The formula says "recency × 0.4" without specifying normalisation.
**How to avoid:** `_recency_score()` normalises to [0, 1] using `(ts - min_ts) / (max_ts - min_ts)`. Document this explicitly. Single-message groups get recency = 1.0 by convention.
**Warning signs:** Trust scores > 1.0 or < 0.0 in test output.

### Pitfall 4: LLM Hallucinating source_ts Values
**What goes wrong:** LLM generates plausible-looking but wrong `source_ts` values, breaking provenance linking.
**Why it happens:** Without explicit instruction, LLMs generate approximate values rather than copying exact strings.
**How to avoid:** System prompt must say "copy the ts value verbatim from the message that stated this rule". Post-extraction validation: for each returned `ExtractedRule`, verify `source_ts` exists in the set of message IDs that were sent to the LLM.
**Warning signs:** `source_ts` values in extracted rules that don't match any `message_id` in the input batch.

### Pitfall 5: Importing anthropic at Module Level in Tests
**What goes wrong:** `import anthropic` triggers SDK initialisation. If `ANTHROPIC_API_KEY` is missing from the test environment, tests fail at import time rather than at the test that actually needs the API.
**Why it happens:** `RuleExtractor.__init__` receives a client, but if the module imports anthropic globally and tests import the module, the import itself can fail.
**How to avoid:** The `RuleExtractor` class accepts a pre-constructed `anthropic.Anthropic` instance. In tests, pass a `MagicMock()`. The test file itself does not need to `import anthropic` at all.
**Warning signs:** Tests fail with `anthropic.AuthenticationError` before any test function runs.

### Pitfall 6: Chunking Boundary Splits a Thread
**What goes wrong:** Thread replies are split across two LLM calls. The parent message goes in chunk 1; the reply (which contradicts it) goes in chunk 2. The LLM sees only half the context and may miss the contradiction in the extracted keywords.
**Why it happens:** Naive chunking by message count ignores thread boundaries.
**How to avoid:** `chunk_by_thread()` always keeps all messages with the same `thread_id` together. A thread is only split if it exceeds `MAX_MESSAGES_PER_CHUNK` by itself (rare for Slack threads).
**Warning signs:** Extracted rules from related threads have no keyword overlap.

---

## Code Examples

Verified patterns from official sources:

### messages.parse() with Pydantic model
```python
# Source: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
from pydantic import BaseModel
from anthropic import Anthropic

client = Anthropic()

class MyOutput(BaseModel):
    rules: list[str]

response = client.messages.parse(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[{"role": "user", "content": "..."}],
    output_format=MyOutput,
)

result: MyOutput = response.parsed_output
```

### Token counting before inference
```python
# Source: https://platform.claude.com/docs/en/build-with-claude/token-counting
import anthropic

client = anthropic.Anthropic()

response = client.messages.count_tokens(
    model="claude-sonnet-4-20250514",
    system="You are a scientist",
    messages=[{"role": "user", "content": "Hello"}],
)

print(response.input_tokens)  # Returns: int
```

### Rich Table with styled columns
```python
# Source: https://rich.readthedocs.io/en/latest/tables.html
from rich.console import Console
from rich.table import Table

table = Table(title="Conflicts", show_lines=True)
table.add_column("Rule", style="white")
table.add_column("Score", justify="right", style="bold magenta")

table.add_row("Enterprise pricing is $500/mo", "0.82")
table.add_row("Enterprise pricing is $450/mo", "0.41")

console = Console()
console.print(table)
```

### pytest MagicMock for Anthropic client
```python
# Source: https://docs.pytest.org/en/stable/how-to/monkeypatch.html
from unittest.mock import MagicMock
from src.models.extracted_rule import ExtractionBatch

def make_mock_client(batch: ExtractionBatch) -> MagicMock:
    mock_response = MagicMock()
    mock_response.parsed_output = batch

    mock_client = MagicMock()
    mock_client.messages.parse.return_value = mock_response
    return mock_client
```

### Pydantic v2 model_validate_json
```python
# Source: https://docs.pydantic.dev/latest/concepts/json/
from pydantic import BaseModel

class RoleConfig(BaseModel):
    role_weights: dict[str, float]

config = RoleConfig.model_validate_json('{"role_weights": {"U001": 0.9}}')
# Returns typed RoleConfig instance; raises ValidationError on bad input
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `messages.create()` + manual JSON parse | `messages.parse(output_format=MyModel)` | Late 2025 (Anthropic structured outputs GA) | Eliminates JSON parsing bugs; returns typed Pydantic objects directly |
| Beta header `structured-outputs-2025-11-13` | No beta header needed | Late 2025 | `messages.parse()` is stable; no beta opt-in required |
| `output_format` parameter | `output_config.format` (internal) | Late 2025 | `messages.parse()` abstracts this; planner does not need to set `output_config` directly |

**Deprecated/outdated:**
- `claude-sonnet-4-20250514`: Deprecated, retirement June 15 2026. Still functional until then. Successor: `claude-sonnet-4-6`.
- Beta header `anthropic-beta: structured-outputs-2025-11-13`: No longer needed with `messages.parse()`.

---

## Open Questions

1. **source_ts validation strategy**
   - What we know: LLMs sometimes fabricate values that look like valid timestamps
   - What's unclear: Whether to raise an error or silently drop rules with unrecognised `source_ts`
   - Recommendation: Log a warning and drop the rule. A hardened extractor is Phase 3 work. For Phase 2, warn and continue.

2. **Corroboration scoring for singletons**
   - What we know: A rule that is the only rule in a conflict group has no corroboration peers
   - What's unclear: Should singleton corroboration be 0.0 (no one else agrees) or 1.0 (no one disagrees)?
   - Recommendation: Set to 1.0 for singletons — absence of contradiction is not the same as absence of support. Document this choice as a constant `SINGLETON_CORROBORATION = 1.0`.

3. **Storage path for extracted rules**
   - What we know: Phase 1 uses `output/raw/slack/processed/` for normalized messages
   - What's unclear: Whether extracted rules should live in `output/extracted/` or alongside the source file
   - Recommendation: Use `output/extracted/{source_stem}.json`. Keeps extracted data separate from raw ingestion output. Follows the same flat-file-per-source pattern Phase 1 established.

4. **`conflicts` command input: file path or auto-discover?**
   - What we know: CLI-02 says "view all unresolved conflicts" — implies scanning all extracted rule files
   - What's unclear: Whether the user passes a specific extracted rules file or the command scans `output/extracted/`
   - Recommendation: Auto-discover all `.json` files in `output/extracted/`. Add an optional `--rules-dir` flag to override. Simpler UX for the demo case.

---

## Sources

### Primary (HIGH confidence)
- `https://platform.claude.com/docs/en/build-with-claude/structured-outputs` — `messages.parse()` method, `output_format` parameter, Pydantic integration
- `https://platform.claude.com/docs/en/build-with-claude/token-counting` — `client.messages.count_tokens()` API, Python example, pricing (free)
- `https://platform.claude.com/docs/en/about-claude/models/overview` — Model deprecation status for `claude-sonnet-4-20250514`, confirmed retirement June 15 2026
- `https://rich.readthedocs.io/en/latest/tables.html` — `Table`, `add_column()`, `add_row()`, constructor parameters
- `https://docs.pydantic.dev/latest/concepts/json/` — `model_validate_json()`, nested model handling

### Secondary (MEDIUM confidence)
- `https://docs.pytest.org/en/stable/how-to/monkeypatch.html` — monkeypatch and MagicMock patterns for class method patching; consistent with multiple sources
- Phase 1 codebase (`src/models/raw_message.py`, `src/storage/store.py`, `src/pipeline/slack_ingestor.py`) — established patterns this phase must follow

### Tertiary (LOW confidence)
- WebSearch results on LLM extraction prompt engineering patterns — general best practices not verified against Anthropic-specific documentation; use as guidance only

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries verified against existing pyproject.toml and official docs; no new dependencies
- Architecture: HIGH — `messages.parse()` verified via official Anthropic docs; trust scoring formula is specified in requirements; storage pattern matches Phase 1 implementation
- Pitfalls: MEDIUM — deprecation warning is HIGH (verified from official model list); scope/normalisation pitfalls are MEDIUM (derived from requirements analysis + general LLM extraction knowledge)

**Research date:** 2026-05-17
**Valid until:** 2026-06-01 (stable libraries; but note model deprecation deadline of 2026-06-15)
