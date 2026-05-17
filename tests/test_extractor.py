# tests/test_extractor.py
from __future__ import annotations
from unittest.mock import MagicMock
import pytest
from src.models.extracted_rule import ExtractionBatch, ExtractedRule
from src.models.raw_message import RawMessage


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
    def test_extracts_at_least_one_rule_from_pricing_messages(
        self, sample_slack_messages: list[RawMessage]
    ) -> None:
        from src.pipeline.rule_extractor import RuleExtractor

        expected_rule = ExtractedRule(
            content="Enterprise plan is $500/month",
            keywords=["pricing", "enterprise"],
            scope="enterprise pricing",
            source_ts="1700000001.000100",
            author_id="U001",
            author_role="head_of_support",
            channel="fixtures",
            timestamp=1700000001.0001,
        )
        mock_client = make_mock_client([expected_rule])
        extractor = RuleExtractor(client=mock_client)

        rules = extractor.extract(sample_slack_messages[:5])

        assert len(rules) >= 1
        assert rules[0].source_ts == "1700000001.000100"
        mock_client.messages.parse.assert_called_once()

    def test_returns_empty_for_noise_messages(self) -> None:
        from src.pipeline.rule_extractor import RuleExtractor

        noise = [
            RawMessage(
                message_id="1700000040.000100",
                thread_id="1700000040.000100",
                is_reply=False,
                channel="general",
                author_id="U003",
                author_name="carol",
                author_role=None,
                text="Has anyone seen the new coffee machine?",
                timestamp=1700000040.0001,
            )
        ]
        mock_client = make_mock_client([])
        extractor = RuleExtractor(client=mock_client)

        rules = extractor.extract(noise)

        assert rules == []

    def test_source_ts_validated_against_input_messages(self) -> None:
        """Rules with source_ts not in the input batch are dropped with a warning."""
        from src.pipeline.rule_extractor import RuleExtractor

        bad_rule = ExtractedRule(
            content="Hallucinated rule",
            keywords=["pricing"],
            scope="enterprise pricing",
            source_ts="9999999999.000000",  # not in input
            author_id="U001",
            author_role=None,
            channel="general",
            timestamp=9999999999.0,
        )
        noise = [
            RawMessage(
                message_id="1700000040.000100",
                thread_id="1700000040.000100",
                is_reply=False,
                channel="general",
                author_id="U001",
                author_name="alice",
                author_role="head_of_support",
                text="Some message",
                timestamp=1700000040.0001,
            )
        ]
        mock_client = make_mock_client([bad_rule])
        extractor = RuleExtractor(client=mock_client)

        rules = extractor.extract(noise)

        assert rules == []  # bad source_ts dropped


class TestChunkByThread:
    def test_keeps_thread_replies_with_parent(self) -> None:
        from src.pipeline.rule_extractor import chunk_by_thread

        parent = RawMessage(
            message_id="1700000001.000100",
            thread_id="1700000001.000100",
            is_reply=False,
            channel="general",
            author_id="U001",
            author_name="alice",
            author_role="head_of_support",
            text="Parent message",
            timestamp=1700000001.0001,
        )
        reply = RawMessage(
            message_id="1700000002.000100",
            thread_id="1700000001.000100",
            is_reply=True,
            channel="general",
            author_id="U002",
            author_name="bob",
            author_role="founder",
            text="Reply message",
            timestamp=1700000002.0001,
        )

        chunks = chunk_by_thread([parent, reply])

        # Parent and reply must be in the same chunk
        assert len(chunks) == 1
        assert len(chunks[0]) == 2

    def test_splits_into_multiple_chunks_when_over_limit(self) -> None:
        from src.pipeline.rule_extractor import chunk_by_thread, MAX_MESSAGES_PER_CHUNK

        # Create 25 independent messages (each its own thread)
        messages = [
            RawMessage(
                message_id=f"17000000{i:02d}.000100",
                thread_id=f"17000000{i:02d}.000100",
                is_reply=False,
                channel="general",
                author_id="U001",
                author_name="alice",
                author_role=None,
                text=f"Message {i}",
                timestamp=float(f"17000000{i:02d}.0001"),
            )
            for i in range(25)
        ]

        chunks = chunk_by_thread(messages)

        assert len(chunks) > 1
        for chunk in chunks:
            assert len(chunk) <= MAX_MESSAGES_PER_CHUNK
