# src/pipeline/rule_extractor.py
from __future__ import annotations
import logging
from collections import defaultdict

from src.models.extracted_rule import ExtractionBatch, ExtractedRule
from src.models.raw_message import RawMessage

logger = logging.getLogger(__name__)

# TODO: deprecated model — migrate to claude-sonnet-4-6 before 2026-06-15
MODEL = "claude-sonnet-4-20250514"

TOKEN_LIMIT_PER_CHUNK = 4000
MIN_MESSAGES_PER_CHUNK = 10
MAX_MESSAGES_PER_CHUNK = 20

SYSTEM_PROMPT = """You extract decision rules from team Slack messages.

A rule is a statement about HOW the team operates: pricing, refund policies, SLAs,
escalation paths, exceptions, or process decisions. NOT social chat, greetings, reactions,
bot notifications, or general discussion.

Return rules as a JSON array. If no rules exist, return an empty array.

For each rule:
- content: the rule as a complete, self-contained sentence
- keywords: 2-5 lowercase topic words (e.g. ["pricing", "enterprise"])
- scope: the specific domain (e.g. "enterprise pricing", "annual customer refunds")
- source_ts: copy the ts value VERBATIM from the message that stated this rule
- author_id: copy the user value VERBATIM from the source message header
- author_role: copy the author_role value from the header if provided, else null
- channel: copy the channel value from the messages
- timestamp: copy the ts value as a float

Only extract what is explicitly stated. Do not infer or hallucinate values."""


def _format_messages(messages: list[RawMessage]) -> str:
    lines = []
    for msg in messages:
        lines.append(
            f"[ts={msg.message_id}] [user={msg.author_id}] "
            f"[author_role={msg.author_role}] [channel={msg.channel}]\n{msg.text}"
        )
    return "\n\n".join(lines)


def chunk_by_thread(messages: list[RawMessage]) -> list[list[RawMessage]]:
    """Group messages by thread_id first, then batch into chunks up to MAX_MESSAGES_PER_CHUNK.

    Thread integrity guarantee: all messages sharing a thread_id are placed in the same
    chunk. A thread that alone exceeds MAX_MESSAGES_PER_CHUNK becomes its own oversized chunk.
    """
    threads: dict[str, list[RawMessage]] = defaultdict(list)
    for msg in messages:
        threads[msg.thread_id].append(msg)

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


class RuleExtractor:
    """Extracts decision rules from RawMessage chunks via LLM structured output.

    Accepts a pre-constructed anthropic.Anthropic client for testability.
    Tests pass a MagicMock — no live API key required.
    """

    def __init__(self, client: object) -> None:
        self._client = client

    def extract(self, messages: list[RawMessage]) -> list[ExtractedRule]:
        """Extract rules from a flat list of messages. Returns empty list for noise.

        Validates that every returned rule's source_ts matches a message_id in the
        input batch. Rules with unrecognised source_ts are dropped with a warning.
        """
        valid_ts: set[str] = {msg.message_id for msg in messages}
        user_content = _format_messages(messages)

        response = self._client.messages.parse(
            model=MODEL,
            max_tokens=2048,
            temperature=0,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
            output_format=ExtractionBatch,
        )

        rules: list[ExtractedRule] = response.parsed_output.rules
        validated: list[ExtractedRule] = []
        for rule in rules:
            if rule.source_ts not in valid_ts:
                logger.warning(
                    "Dropping rule with unrecognised source_ts=%r (not in input batch)",
                    rule.source_ts,
                )
                continue
            validated.append(rule)

        return validated

    def extract_all(self, messages: list[RawMessage]) -> list[ExtractedRule]:
        """Chunk messages by thread, then extract rules from each chunk.

        Use this method in production. Use extract() in tests for direct control.
        """
        all_rules: list[ExtractedRule] = []
        for chunk in chunk_by_thread(messages):
            all_rules.extend(self.extract(chunk))
        return all_rules
