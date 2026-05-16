from __future__ import annotations
from pydantic import BaseModel, ConfigDict


class RawMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str          # Slack ts value — unique within a channel
    thread_id: str           # Slack thread_ts — equals message_id for parent messages
    is_reply: bool           # True when thread_ts != ts
    channel: str             # Channel name from the export directory name
    author_id: str           # Slack user ID (e.g., "U001")
    author_name: str         # Resolved display name from users.json
    author_role: str | None  # From ROLE_MAP; None if unmapped
    text: str                # Message text content
    timestamp: float         # Unix timestamp (Slack ts cast to float)
    source: str = "slack"    # Source system identifier
