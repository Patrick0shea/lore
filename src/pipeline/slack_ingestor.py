from __future__ import annotations
import json
from pathlib import Path

from rich.console import Console

from src.models.raw_message import RawMessage
from src.pipeline.base_ingestor import BaseIngestor

_console = Console(stderr=True)

# Role map keyed by display_name (lowercased).
# Add known usernames here. Unmapped users get author_role = None.
ROLE_MAP: dict[str, str] = {
    "alice": "head_of_support",
    "bob": "founder",
}


def load_users(path: Path) -> dict[str, dict]:
    """Load users.json and return a dict keyed by Slack user ID.

    Args:
        path: Path to users.json from a Slack export.

    Returns:
        {user_id: user_object} dict. Returns empty dict if file not found,
        logging a warning. Downstream normalization falls back to user_id
        as display name when the map is empty.
    """
    if not path.exists():
        _console.print(
            f"[yellow]Warning:[/yellow] users.json not found at {path}. "
            "author_name will fall back to user_id; author_role will be None for all users."
        )
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {u["id"]: u for u in raw}


class SlackIngestor(BaseIngestor):
    """Ingestor for Slack export channel JSON files.

    Implements BaseIngestor so it can be swapped for future source types
    (Teams, email) without modifying the CLI or storage layer.
    """

    def __init__(self, users: dict[str, dict]) -> None:
        """
        Args:
            users: Mapping of Slack user ID -> user object from users.json.
                   Produced by load_users(). Pass {} if users.json unavailable.
        """
        self._users = users

    def ingest(self, source: Path) -> list[RawMessage]:
        """Parse a single Slack channel JSON file into normalized RawMessage records.

        Args:
            source: Path to a daily channel JSON file (e.g., general/2024-01-15.json).
                    The channel name is derived from source.parent.name.

        Returns:
            Filtered, normalized list of RawMessage. Bot and system messages excluded.
        """
        raw: list[dict] = json.loads(source.read_text(encoding="utf-8"))
        channel = source.parent.name
        messages = []
        for msg in raw:
            if self._is_noise(msg):
                continue
            messages.append(self._normalize(msg, channel=channel))
        return messages

    def _is_noise(self, msg: dict) -> bool:
        """Return True if this message should be excluded from output.

        Three-part filter (any one condition is sufficient to exclude):
          1. bot_id present: integration or bot post
          2. subtype present AND subtype != 'thread_broadcast': system message
             (thread_broadcast is a human reply reposted to channel — keep it)
          3. user field absent: non-human message with no sender
        """
        if "bot_id" in msg:
            return True
        subtype = msg.get("subtype")
        if subtype and subtype != "thread_broadcast":
            return True
        if "user" not in msg:
            return True
        return False

    def _normalize(self, msg: dict, channel: str) -> RawMessage:
        """Convert a raw Slack message dict to a RawMessage instance."""
        ts: str = msg["ts"]
        thread_ts: str = msg.get("thread_ts", ts)
        user_id: str = msg["user"]

        user_obj = self._users.get(user_id, {})
        display_name: str = (
            user_obj.get("profile", {}).get("display_name")
            or user_obj.get("name")
            or user_id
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
