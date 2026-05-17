from __future__ import annotations
import json
import pytest
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def sample_slack_data() -> list[dict]:
    """Load sample_slack.json as a list of raw message dicts.

    Session-scoped: loaded once per test run. Use this when tests need
    to inspect raw Slack message structure before normalization.
    """
    return json.loads((FIXTURES_DIR / "sample_slack.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def sample_slack_path() -> Path:
    """Return the path to sample_slack.json.

    Use this when testing the file-based ingestor interface (ingestor.ingest(path)).
    """
    return FIXTURES_DIR / "sample_slack.json"


@pytest.fixture(scope="session")
def sample_users_data() -> dict[str, dict]:
    """Load users.json as a dict keyed by Slack user ID.

    Matches the format SlackIngestor.__init__ expects.
    """
    raw = json.loads((FIXTURES_DIR / "users.json").read_text(encoding="utf-8"))
    return {u["id"]: u for u in raw}


@pytest.fixture(scope="session")
def sample_slack_messages(sample_slack_path, sample_users_data):
    """Return ingested RawMessage list from sample_slack.json fixture."""
    from src.pipeline.slack_ingestor import SlackIngestor
    ingestor = SlackIngestor(users=sample_users_data)
    return ingestor.ingest(sample_slack_path)
