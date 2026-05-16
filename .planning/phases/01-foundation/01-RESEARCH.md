# Phase 1: Foundation - Research

**Researched:** 2026-05-16
**Domain:** Python data ingestion pipeline — Slack export JSON parsing, Pydantic v2 data models, ABC interface pattern, Typer CLI, pytest fixtures
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INGEST-01 | User can run `ingest --source <file>` on a Slack export JSON and receive normalized RawMessage records written to raw/slack/processed/ | Typer CLI subcommand pattern; file I/O via pathlib; Pydantic v2 model_dump_json() for serialization |
| INGEST-02 | Ingestor traverses thread replies via thread_ts so reply messages are included in extraction context | Slack export thread_ts/ts comparison logic; inline reply detection within daily channel JSON files |
| INGEST-03 | Ingestor filters out bot messages (by bot_id presence) and system messages (by subtype) before producing RawMessage records | Slack message field filter rules: exclude on bot_id presence OR subtype presence (except thread_broadcast) OR missing user field |
| INGEST-04 | Ingestor applies hardcoded role map to assign author_role to known usernames; unmapped users get author_role = None | users.json profile.title field parsing; Optional[str] field on RawMessage Pydantic model |
| INGEST-05 | Ingestor implements abstract BaseIngestor interface so future source parsers (Teams, email) can be added without changing downstream code | Python ABC + abstractmethod pattern; concrete SlackIngestor subclass |
| TEST-01 | tests/fixtures/sample_slack.json exists with ~20 messages across 2 threads containing a pricing conflict | Slack export JSON structure; fixture design with thread_ts grouping |
| TEST-02 | Test fixture contains a refund rule with an exception for annual customers | Fixture message authoring pattern; explicit vs. inferred rule test cases |
| TEST-03 | Test fixture contains noise messages that should produce zero extracted rules | Fixture noise message types: bot_message, channel_join, off-topic chat |
</phase_requirements>

---

## Summary

Phase 1 builds the ingestion foundation: a Typer CLI command that reads a Slack export JSON file and writes normalized RawMessage records to disk. The pipeline is pure Python — no LLM calls. All complexity is in understanding the Slack export format (thread handling, bot filtering, user resolution) and creating a clean abstraction boundary via BaseIngestor.

The Slack export JSON format is well-documented and stable. Thread replies in a daily channel file appear inline as message objects where `thread_ts != ts`. Bot messages are identified by a `bot_id` field OR a `subtype` field. The users.json file provides the user ID to username mapping needed for author_role assignment. This is mechanical parsing work with known edge cases — not algorithmic complexity.

The BaseIngestor ABC defines the extensibility contract. The concrete SlackIngestor implements it. Adding Teams or email support in a future phase requires implementing the same interface, not modifying any downstream pipeline code. This is the entire architectural point of INGEST-05.

**Primary recommendation:** Build `RawMessage` Pydantic model first, then `BaseIngestor` ABC, then `SlackIngestor` concrete class, then the `ingest` Typer command. Wire them in that order. Write the test fixture before writing the ingestor — it will clarify edge cases.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.12 (min 3.11) | Runtime | Project-specified; 3.12 faster interpreter |
| pydantic | `>=2.13.4` | RawMessage schema, model_dump_json() serialization | Project-specified; v2 required for ConfigDict, model_validate_json() |
| typer | `>=0.25.1` | `ingest --source <file>` CLI command | Project-specified; type-hint driven, integrates with Rich |
| rich | `>=15.0.0` | Terminal output, progress display | Project-specified; pairs natively with Typer |
| python-dotenv | `>=1.2.2` | .env loading at CLI entrypoint | Project-specified; needed even if Phase 1 has no LLM calls, establishes pattern |
| pytest | `>=9.0.2` | Test runner | Project-specified |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pathlib (stdlib) | N/A | File I/O, path construction | All file read/write; never use `open()` with raw string paths |
| json (stdlib) | N/A | Parsing Slack export JSON files | Slack export files are standard JSON; no third-party parser needed |
| abc (stdlib) | N/A | BaseIngestor abstract interface | Defines the extensibility contract for INGEST-05 |
| collections.defaultdict (stdlib) | N/A | Grouping thread replies by thread_ts | Standard grouping pattern in ingestion traversal |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| stdlib abc.ABC | Protocol (typing) | Protocol uses structural typing — better for duck typing, but does not enforce implementation at instantiation time. ABC enforces it. For INGEST-05 ("adding a new parser requires implementing one class"), ABC is more explicit and catches missing implementations immediately. Use ABC. |
| Pydantic BaseModel for RawMessage | dataclass | Pydantic gives model_dump_json(), model_validate_json(), and field validation for free. The rest of the pipeline already depends on Pydantic. Use Pydantic. |
| pathlib.Path | os.path | pathlib is the modern stdlib approach, integrates cleanly with type hints and Pydantic's FilePath types. Always prefer pathlib. |

**Installation (nothing new — already in pyproject.toml):**
```bash
uv add anthropic>=0.102.0 pydantic>=2.13.4 typer>=0.25.1 rich>=15.0.0 python-dotenv>=1.2.2
uv add --dev pytest>=9.0.2 ruff>=0.15.13
```

---

## Architecture Patterns

### Recommended Project Structure (Phase 1 subset)

```
src/
├── models/
│   └── raw_message.py      # RawMessage Pydantic model — the output contract
├── pipeline/
│   ├── base_ingestor.py    # BaseIngestor ABC — the extensibility interface
│   └── slack_ingestor.py   # SlackIngestor(BaseIngestor) — concrete implementation
├── storage/
│   └── store.py            # save_json(), load_json() — no open() in pipeline modules
└── cli.py                  # Typer app with `ingest` subcommand
tests/
├── fixtures/
│   └── sample_slack.json   # ~20 messages, 2 threads, pricing conflict + refund + noise
├── conftest.py             # shared fixture: load sample_slack.json via pathlib
└── test_ingestor.py        # unit tests for SlackIngestor
output/                     # gitignored runtime artifacts
└── raw/
    └── slack/
        └── processed/      # normalized RawMessage JSON files written here
```

### Pattern 1: RawMessage Pydantic Model

**What:** A Pydantic v2 BaseModel defining the normalized message contract. All fields needed downstream are explicit. Fields not present in the source default to None.

**When to use:** Define this before writing any ingestor code. It is the contract.

```python
# src/models/raw_message.py
from __future__ import annotations
from pydantic import BaseModel, ConfigDict


class RawMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str          # Slack ts value — unique within a channel
    thread_id: str           # Slack thread_ts — same as message_id for parent messages
    is_reply: bool           # True if thread_ts != ts
    channel: str             # Channel name from the export directory name
    author_id: str           # Slack user ID (e.g., "U01ABC123")
    author_name: str         # Resolved display name from users.json
    author_role: str | None  # Assigned from hardcoded role map; None if unmapped
    text: str                # Message text content
    timestamp: float         # Unix timestamp (Slack ts as float)
    source: str = "slack"    # Source system identifier — enables BaseIngestor routing
```

**Serialization:**
```python
# Writing to disk
messages: list[RawMessage] = [...]
json_str = "[" + ",".join(m.model_dump_json() for m in messages) + "]"
output_path.write_text(json_str)

# Reading from disk
import json
raw = json.loads(output_path.read_text())
messages = [RawMessage.model_validate(m) for m in raw]
```

**Source:** Pydantic v2 official docs — https://pydantic.dev/docs/validation/latest/concepts/models/ (HIGH confidence)

### Pattern 2: BaseIngestor ABC

**What:** Abstract base class defining the single method all ingestors must implement. Enforces the contract at class instantiation time.

**When to use:** Define once. Concrete ingestors inherit and implement `ingest()`. CLI calls `ingestor.ingest(source)` without knowing whether it's Slack, Teams, or email.

```python
# src/pipeline/base_ingestor.py
from abc import ABC, abstractmethod
from pathlib import Path
from src.models.raw_message import RawMessage


class BaseIngestor(ABC):
    """Interface for all source-specific ingestors.

    Adding a new source (Teams, email) requires implementing this class only.
    No changes to the CLI, storage layer, or downstream pipeline.
    """

    @abstractmethod
    def ingest(self, source: Path) -> list[RawMessage]:
        """Parse source and return normalized RawMessage records.

        Args:
            source: Path to the source file or directory.

        Returns:
            List of normalized RawMessage instances. Empty list if source
            contains no human messages (bots/system filtered).
        """
        ...
```

**What happens if a subclass forgets to implement `ingest()`:**
```python
class BrokenIngestor(BaseIngestor):
    pass  # forgot to implement ingest()

obj = BrokenIngestor()
# TypeError: Can't instantiate abstract class BrokenIngestor
# with abstract method ingest
```

**Source:** Python stdlib abc docs — https://docs.python.org/3/library/abc.html (HIGH confidence)

### Pattern 3: SlackIngestor Thread Traversal

**What:** Concrete ingestor for Slack export JSON. Handles thread_ts logic, bot filtering, and role assignment in a single pass.

**Slack export structure facts (verified):**
- Export is a directory containing subdirectories named by channel
- Each channel subdirectory contains one JSON file per day: `YYYY-MM-DD.json`
- Each daily file contains a JSON array of message objects
- Thread replies appear **inline** in the same daily file as their parent message
- A message is a reply when `thread_ts != ts`
- A message is a parent with replies when `thread_ts == ts` AND `reply_count > 0`
- Bot messages have `bot_id` field present OR `subtype` field present
- Human messages have a `user` field with the Slack user ID

**When to use:** When `source` is a Slack export JSON file (single channel, single day, for Phase 1 fixture-driven testing).

```python
# src/pipeline/slack_ingestor.py
import json
from collections import defaultdict
from pathlib import Path
from src.models.raw_message import RawMessage
from src.pipeline.base_ingestor import BaseIngestor


# Hardcoded role map: Slack display_name -> role label
ROLE_MAP: dict[str, str] = {
    "alice": "head_of_support",
    "bob": "founder",
    # Add known names here; unmapped users get None
}


class SlackIngestor(BaseIngestor):

    def __init__(self, users: dict[str, dict]) -> None:
        """
        Args:
            users: Mapping of Slack user ID -> user object from users.json.
                   Example: {"U01ABC": {"id": "U01ABC", "name": "alice", ...}}
        """
        self._users = users

    def ingest(self, source: Path) -> list[RawMessage]:
        """Parse a single Slack channel JSON file into RawMessage records."""
        raw = json.loads(source.read_text(encoding="utf-8"))
        messages = []
        for msg in raw:
            if self._is_noise(msg):
                continue
            messages.append(self._normalize(msg, channel=source.parent.name))
        return messages

    def _is_noise(self, msg: dict) -> bool:
        """Return True if message should be excluded from output."""
        # Bot messages: have bot_id field
        if "bot_id" in msg:
            return True
        # System messages: have subtype field (except thread_broadcast, which is
        # a legitimate reply reposted to channel)
        subtype = msg.get("subtype")
        if subtype and subtype != "thread_broadcast":
            return True
        # Messages without a user field are not from a human
        if "user" not in msg:
            return True
        return False

    def _normalize(self, msg: dict, channel: str) -> RawMessage:
        """Convert a raw Slack message dict to a RawMessage instance."""
        ts = msg["ts"]
        thread_ts = msg.get("thread_ts", ts)
        user_id = msg["user"]
        user_obj = self._users.get(user_id, {})
        display_name = (
            user_obj.get("profile", {}).get("display_name")
            or user_obj.get("name", user_id)
        )
        return RawMessage(
            message_id=ts,
            thread_id=thread_ts,
            is_reply=(thread_ts != ts),
            channel=channel,
            author_id=user_id,
            author_name=display_name,
            author_role=ROLE_MAP.get(display_name.lower()),
            text=msg.get("text", ""),
            timestamp=float(ts),
        )
```

### Pattern 4: Typer CLI Subcommand

**What:** Typer app with an `ingest` subcommand that accepts `--source` as a required `Path` argument.

**When to use:** The CLI is the public interface. Subcommands map 1:1 to pipeline stages.

```python
# src/cli.py
import typer
from pathlib import Path
from rich.console import Console
from dotenv import load_dotenv

load_dotenv()  # Load .env at startup — establishes pattern for Phase 2 LLM calls

app = typer.Typer(help="Noledge: surface contradictions in your team's Slack history.")
console = Console()


@app.command()
def ingest(
    source: Path = typer.Option(..., "--source", help="Path to Slack export JSON file"),
    output: Path = typer.Option(
        Path("output/raw/slack/processed"),
        "--output",
        help="Directory to write normalized RawMessage JSON",
    ),
) -> None:
    """Parse a Slack export and write normalized RawMessage records to disk."""
    from src.pipeline.slack_ingestor import SlackIngestor, load_users
    from src.storage.store import save_messages

    if not source.exists():
        console.print(f"[red]Error:[/red] Source file not found: {source}")
        raise typer.Exit(code=1)

    users = load_users(source.parent.parent / "users.json")
    ingestor = SlackIngestor(users=users)
    messages = ingestor.ingest(source)

    output.mkdir(parents=True, exist_ok=True)
    out_file = output / f"{source.stem}.json"
    save_messages(messages, out_file)

    console.print(
        f"[green]Ingested[/green] {len(messages)} messages → {out_file}"
    )


if __name__ == "__main__":
    app()
```

**pyproject.toml entry point:**
```toml
[project.scripts]
noledge = "src.cli:app"
```

**Run without install:**
```bash
uv run python -m src.cli ingest --source slack-export/general/2024-01-15.json
```

**Source:** Typer official docs — https://typer.tiangolo.com/tutorial/package/ (HIGH confidence)

### Pattern 5: Pytest Fixture for Slack JSON

**What:** A static JSON fixture file that functions as the known-good test input. Loaded via conftest.py using pathlib.

**Directory layout:**
```
tests/
├── conftest.py
├── fixtures/
│   └── sample_slack.json     # The fixture — NOT generated, hand-authored
└── test_ingestor.py
```

**conftest.py pattern:**
```python
# tests/conftest.py
import json
import pytest
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def sample_slack_data() -> list[dict]:
    """Load the sample Slack export fixture. Session-scoped: loaded once per run."""
    return json.loads((FIXTURES_DIR / "sample_slack.json").read_text())


@pytest.fixture(scope="session")
def sample_slack_path() -> Path:
    """Return the path to the fixture file (for testing file-based ingestor)."""
    return FIXTURES_DIR / "sample_slack.json"
```

**Source:** pytest official docs — https://docs.pytest.org/en/stable/how-to/fixtures.html (HIGH confidence) and pytest-with-eric.com pattern (MEDIUM confidence)

### Anti-Patterns to Avoid

- **Filtering bots in the extractor, not the ingestor:** The filter must happen at ingestion. The extractor should never see bot content. Filtering later wastes tokens (Phase 2) and creates invisible noise in the RawMessage output.
- **Building thread traversal as a recursive lookup:** Slack exports have replies inline in the daily file. There is no recursive structure to traverse — just `thread_ts != ts`. Don't build complexity that the format doesn't require.
- **Using `open()` directly in pipeline modules:** All file I/O goes through `storage/store.py`. This prevents coupling pipeline logic to a specific I/O backend.
- **Storing users.json lookup inside the BaseIngestor:** The `users` mapping is Slack-specific. Keep it in `SlackIngestor.__init__()`, not in the base class.
- **Trying to combine Pydantic BaseModel with ABC for BaseIngestor:** The ingestor is not a data model — it's a service class. Use `class SlackIngestor(BaseIngestor)` with plain `ABC`, not `BaseModel`. Mixing them creates MRO complications with abstract properties (confirmed issue in Pydantic GitHub #11939).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Slack export parsing | Custom parser for every field combination | Read the spec + use simple dict access | Slack export format is stable and documented; field access is `msg.get("field", default)` — no library needed |
| JSON serialization of Pydantic models | Manual `json.dumps(obj.__dict__)` | `model.model_dump_json()` and `Model.model_validate_json()` | Pydantic handles field aliases, type coercion, optional fields; hand-rolling breaks when fields change |
| Abstract interface enforcement | `if not hasattr(self, "ingest"): raise NotImplementedError` | `abc.ABC` + `@abstractmethod` | ABC enforces at class instantiation time, not at method call time. Catches the missing implementation immediately. |
| File path construction | String concatenation `dir + "/" + name` | `pathlib.Path` | Path handles OS differences, provides `.parent`, `.stem`, `.suffix`, `.mkdir(parents=True)` — use it |
| Test fixture loading | Inline dicts in test functions | External `tests/fixtures/sample_slack.json` + conftest.py | External JSON fixture is readable, editable without touching test code, and can be used as the actual demo input |

**Key insight:** Phase 1 is pure Python parsing — no novel algorithms. The risk is in hand-rolling what the standard library already provides cleanly (abc, pathlib, json) and in misreading the Slack export format.

---

## Common Pitfalls

### Pitfall 1: Assuming Thread Replies Are In a Separate File

**What goes wrong:** Developer looks at the Slack export zip, sees one JSON file per day per channel, assumes threads are elsewhere. Writes ingestor that only processes top-level messages. Thread replies (which often contain the authoritative policy clarification) are silently ignored.

**Why it happens:** Slack's live API separates threads via `conversations.replies`. The export format is different — replies appear inline in the same daily file. Conflating API behavior with export behavior.

**How to avoid:** A message is a reply when `thread_ts != ts`. Both parent messages and their replies appear in the same `YYYY-MM-DD.json` file. Iterate all messages in the file; use `thread_ts` to group them, not to route them to different files.

**Warning signs:** Test fixture has a thread but the ingestor output contains only the parent message, not the reply.

**Source:** Slack developer docs (docs.slack.dev) + GitHub slack-export-extraction README (HIGH/MEDIUM confidence)

### Pitfall 2: Missing the `thread_broadcast` Subtype Exception

**What goes wrong:** Developer filters all messages with a `subtype` field. But `subtype: "thread_broadcast"` is a reply that was also posted to the channel — it is a legitimate human message from a known user. Filtering it drops content.

**Why it happens:** Treating `subtype` as a binary "this is a system message" signal without reading what the subtypes mean.

**How to avoid:** Filter rule: `if "bot_id" in msg OR (subtype exists AND subtype != "thread_broadcast") OR "user" not in msg: exclude`. The `thread_broadcast` exception is explicit.

**Warning signs:** Fixture messages with `subtype: "thread_broadcast"` never appear in ingestor output.

### Pitfall 3: Treating `profile.title` as Reliable for Role Assignment

**What goes wrong:** Role assignment uses `profile.title` from users.json to assign authority weights. Many users have no title, self-assign creative titles, or have titles that don't match the role map. The INGEST-04 requirement specifies a hardcoded role map by **username** (display_name), not by title. Building title-matching logic instead of display_name matching adds complexity and fragility.

**Why it happens:** Assuming title is more authoritative than name. It isn't — name is more stable.

**How to avoid:** ROLE_MAP keys are display_name values (lowercased). Resolve `profile.display_name` or fall back to `name` from the user object. Match against ROLE_MAP. No title parsing needed in Phase 1.

**Warning signs:** Role assignment breaks for users who have a title field set to an unusual value.

**Source:** PITFALLS.md in this project (MEDIUM confidence, verified against INGEST-04 requirement)

### Pitfall 4: Writing `bot_id` Filter Without Checking `user` Field

**What goes wrong:** Developer only checks `"bot_id" in msg` to exclude bots. Some bot-like messages (integration posts, webhook payloads) don't have `bot_id` but also don't have a `user` field. They pass the filter and become RawMessage records with `author_id = None`, breaking the Pydantic model validation.

**How to avoid:** Three-part filter: exclude on `bot_id` presence, OR `subtype` presence (except thread_broadcast), OR absence of `user` field. All three are needed.

**Warning signs:** Pydantic ValidationError when normalizing messages that lack a `user` field.

**Source:** Slack official docs on message structure (HIGH confidence)

### Pitfall 5: Single-Channel Assumption in the CLI

**What goes wrong:** INGEST-01 specifies `--source <file>` where file is a single Slack export JSON file (one channel, one day). A developer might build the ingestor to walk an entire export directory, which changes the interface contract and makes the test fixture design harder.

**Why it happens:** Thinking ahead to a full export instead of building to the requirement.

**How to avoid:** Phase 1 ingestor takes a single JSON file. The CLI can loop over files from a directory in Phase 2. Build the single-file interface now.

**Warning signs:** Ingestor `__init__` or `ingest()` accepts a directory path, not a file path.

---

## Code Examples

Verified patterns from official sources:

### Slack Export Thread Detection

```python
# Source: docs.slack.dev/messaging/retrieving-messages (HIGH confidence)
# Detect replies inline in a daily export file

def process_messages(messages: list[dict]) -> tuple[list[dict], list[dict]]:
    """Separate parent messages from thread replies."""
    parents = []
    replies = []
    for msg in messages:
        ts = msg.get("ts", "")
        thread_ts = msg.get("thread_ts", ts)
        if thread_ts == ts:
            parents.append(msg)   # Parent message (or standalone)
        else:
            replies.append(msg)   # Reply in a thread
    return parents, replies
```

### Slack Bot/System Message Filter

```python
# Source: Slack export docs + PITFALLS.md (HIGH confidence — matches official field names)

def is_human_message(msg: dict) -> bool:
    """Return True only for messages from real human users."""
    if "bot_id" in msg:
        return False
    subtype = msg.get("subtype")
    if subtype and subtype != "thread_broadcast":
        return False
    if "user" not in msg:
        return False
    return True
```

### Pydantic v2 Model with ConfigDict

```python
# Source: pydantic.dev/docs/validation/latest/concepts/models/ (HIGH confidence)

from pydantic import BaseModel, ConfigDict

class RawMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")  # Reject unknown fields

    message_id: str
    author_role: str | None = None  # None is the explicit default for unmapped users

# Validate from dict
msg = RawMessage.model_validate({"message_id": "123.456", "author_role": None, ...})

# Serialize to JSON string
json_str = msg.model_dump_json()

# Serialize to dict
d = msg.model_dump()
```

### ABC Abstract Interface

```python
# Source: docs.python.org/3/library/abc.html (HIGH confidence)

from abc import ABC, abstractmethod
from pathlib import Path

class BaseIngestor(ABC):
    @abstractmethod
    def ingest(self, source: Path) -> list:
        ...

# This raises TypeError at instantiation, not at call time
class Incomplete(BaseIngestor):
    pass

obj = Incomplete()  # TypeError: Can't instantiate abstract class Incomplete
                    # with abstract method ingest
```

### Typer CLI with Path Option

```python
# Source: typer.tiangolo.com/tutorial/package/ (HIGH confidence)

import typer
from pathlib import Path

app = typer.Typer()

@app.command()
def ingest(
    source: Path = typer.Option(..., "--source", exists=True, help="Slack export JSON"),
) -> None:
    """Ingest a Slack export JSON file."""
    typer.echo(f"Ingesting {source}")
```

### Pytest Fixture Loading JSON

```python
# Source: pytest-with-eric.com + pytest official docs (MEDIUM confidence)

import json
import pytest
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture(scope="session")
def sample_slack_data() -> list[dict]:
    return json.loads((FIXTURES_DIR / "sample_slack.json").read_text())
```

---

## Test Fixture Design

TEST-01, TEST-02, TEST-03 require a hand-authored `tests/fixtures/sample_slack.json`. This file must be crafted to serve multiple test purposes simultaneously.

### Required Content

The fixture is a JSON array of ~20 message objects structured as a single Slack channel day file.

**Thread 1 — Pricing Conflict (TEST-01):**
- Parent message from `alice` (role: head_of_support): "Standard enterprise pricing is $500/month"
- Reply from `bob` (role: founder): "Wait, we agreed on $450/month for enterprise"
- Both messages must have `thread_ts` equal to the parent's `ts`
- Both messages must have different `ts` values

**Thread 2 — Refund Rule with Exception (TEST-02):**
- Parent message: "We don't offer refunds after 30 days"
- Reply: "Exception: annual customers get 60-day refund window"
- Thread structure as above

**Noise Messages (TEST-03):**
- A `bot_message` subtype message (e.g., Slackbot notification)
- A `channel_join` subtype message
- A message with `bot_id` field set (integration post)
- A casual off-topic message ("has anyone seen the new coffee machine?") — this is a human message that passes bot filtering but should produce zero rules when run through the extractor (Phase 2 concern, but include for completeness)

### Fixture JSON Structure

```json
[
  {
    "type": "message",
    "user": "U001",
    "text": "Standard enterprise pricing is $500/month",
    "ts": "1700000001.000001",
    "thread_ts": "1700000001.000001",
    "reply_count": 1,
    "replies": [{"user": "U002", "ts": "1700000002.000001"}]
  },
  {
    "type": "message",
    "user": "U002",
    "text": "Wait, we agreed on $450/month for enterprise accounts",
    "ts": "1700000002.000001",
    "thread_ts": "1700000001.000001",
    "parent_user_id": "U001"
  },
  {
    "type": "message",
    "subtype": "bot_message",
    "text": "Build passed: main branch",
    "ts": "1700000010.000001",
    "bot_id": "B0001"
  },
  {
    "type": "message",
    "subtype": "channel_join",
    "text": "<@U003> has joined the channel",
    "user": "U003",
    "ts": "1700000020.000001"
  }
]
```

A companion `users.json` must be placed alongside the fixture (or in the fixture directory) mapping `U001` → alice (head_of_support) and `U002` → bob (founder).

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `setup.py` + `requirements.txt` | `pyproject.toml` + `uv.lock` | 2023-2024 | Use `uv sync` and `uv add`; no setup.py |
| `abc.ABCMeta` as metaclass argument | `class Foo(ABC)` shorthand | Python 3.4+ | `ABC` helper class is simpler; both work, prefer the shorter form |
| Pydantic v1 `class Config:` | Pydantic v2 `model_config = ConfigDict(...)` | 2023 | v1 Config class raises deprecation warnings; use ConfigDict |
| `json.dumps(obj.dict())` (Pydantic v1) | `obj.model_dump_json()` (Pydantic v2) | 2023 | `dict()` is deprecated in v2; use `model_dump()` or `model_dump_json()` |
| `Model.parse_raw(json_str)` (Pydantic v1) | `Model.model_validate_json(json_str)` (Pydantic v2) | 2023 | `parse_raw()` removed in v2 |

**Deprecated/outdated:**
- `BaseModel.dict()`: Deprecated in Pydantic v2 — use `model_dump()`
- `BaseModel.parse_obj()`: Deprecated in Pydantic v2 — use `model_validate()`
- `BaseModel.parse_raw()`: Deprecated in Pydantic v2 — use `model_validate_json()`
- Slack export `replies` array field: Was marked deprecated in 2019 per some sources — do not rely on it to discover replies. Use `thread_ts != ts` comparison instead.

---

## Open Questions

1. **Should `ingest --source` accept a file or a directory?**
   - What we know: INGEST-01 says `--source <file>`, implying a single JSON file
   - What's unclear: A real Slack export is a directory with many channel subdirectories; operators may want to ingest a whole export at once
   - Recommendation: Build single-file interface for Phase 1 as specified. The CLI can add `--source-dir` in Phase 2 that loops over files and calls the same `SlackIngestor.ingest()` per file.

2. **Where does `users.json` live relative to `--source`?**
   - What we know: A Slack export zip contains a top-level `users.json` alongside channel subdirectories
   - What's unclear: If `--source` is a single channel day file, the users.json is at `source.parent.parent / "users.json"` (two levels up). This is fragile for arbitrary file paths.
   - Recommendation: Add an optional `--users <file>` argument to the CLI. Default to `source.parent.parent / "users.json"` as a best-guess. If users.json is not found, proceed with `author_name = user_id` and `author_role = None` for all messages — log a warning but don't fail.

3. **Output format: one file per channel-day vs. one file total?**
   - What we know: INGEST-01 says records go to `raw/slack/processed/`
   - What's unclear: Whether each invocation of `ingest` produces one file (matching the input) or accumulates into a single file
   - Recommendation: One output file per invocation, named `{input_stem}.json`. This preserves idempotency — re-running ingest on the same source produces the same output file.

---

## Sources

### Primary (HIGH confidence)
- Python stdlib `abc` module — https://docs.python.org/3/library/abc.html — ABC, abstractmethod syntax
- Pydantic v2 official docs — https://pydantic.dev/docs/validation/latest/concepts/models/ — BaseModel, ConfigDict, model_dump_json, model_validate_json
- Typer official docs — https://typer.tiangolo.com/tutorial/package/ — subcommand pattern, pyproject.toml entry point
- Slack developer docs — https://docs.slack.dev/messaging/retrieving-messages/ — thread_ts/ts distinction, bot_id field
- Slack help: How to read data exports — https://slack.com/help/articles/220556107-How-to-read-Slack-data-exports — message subtypes, export format
- pytest official docs — https://docs.pytest.org/en/stable/how-to/fixtures.html — fixture scope, conftest.py

### Secondary (MEDIUM confidence)
- GitHub: yangdanny97/slack-export-extraction — channel directory structure, daily file naming, thread reply inline storage
- pytest-with-eric.com — JSON fixture loading with pathlib, fixtures directory pattern
- MLOps Community: ABC + Pydantic SOLID patterns — combining ABC with data pipeline patterns

### Tertiary (LOW confidence)
- Pydantic GitHub #11939 — abstract property + Pydantic BaseModel MRO issue (confirms: don't mix Pydantic BaseModel with ABC for non-model classes)

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all versions verified in prior project research (STACK.md, 2026-05-16)
- Slack export format: HIGH — verified against official Slack help docs and developer docs
- ABC pattern: HIGH — verified against Python stdlib docs
- Pydantic v2 patterns: HIGH — verified against official Pydantic docs
- Pytest fixture patterns: MEDIUM — verified against official docs + practitioner sources
- Test fixture design: MEDIUM — structure derived from requirements + Slack format; exact field values are illustrative

**Research date:** 2026-05-16
**Valid until:** 2026-06-16 (Slack export format is stable; Pydantic/Typer APIs stable at these versions)
