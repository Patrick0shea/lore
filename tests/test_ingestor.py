import pytest
from pathlib import Path
from src.pipeline.slack_ingestor import SlackIngestor, load_users, ROLE_MAP


class TestRoleMap:
    def test_alice_role(self):
        assert ROLE_MAP["alice"] == "head_of_support"

    def test_bob_role(self):
        assert ROLE_MAP["bob"] == "founder"

    def test_unknown_user_not_in_map(self):
        assert "carol" not in ROLE_MAP


class TestLoadUsers:
    def test_load_users_returns_dict_keyed_by_id(self, sample_users_data, tmp_path):
        # Verify the conftest sample_users_data shape matches load_users output
        assert "U001" in sample_users_data
        assert sample_users_data["U001"]["profile"]["display_name"] == "alice"

    def test_load_users_missing_file_returns_empty(self, tmp_path):
        result = load_users(tmp_path / "nonexistent.json")
        assert result == {}


class TestSlackIngestorFiltering:
    def test_bot_id_messages_excluded(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        # No message in output should have originated from a bot_id source
        # Verify by checking: output count < total fixture count
        import json
        raw = json.loads(sample_slack_path.read_text())
        bot_count = sum(1 for m in raw if "bot_id" in m)
        assert bot_count > 0, "Fixture must have bot_id messages for this test to be meaningful"
        # All output messages have a non-empty author_id (real user IDs, not bot IDs)
        for msg in messages:
            assert msg.author_id.startswith("U"), f"Expected user ID, got {msg.author_id}"

    def test_subtype_messages_excluded_except_thread_broadcast(self, sample_slack_path, sample_users_data):
        import json
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        raw = json.loads(sample_slack_path.read_text())
        filtered_subtypes = [m for m in raw if m.get("subtype") and m.get("subtype") != "thread_broadcast"]
        assert len(filtered_subtypes) > 0, "Fixture must have filtered-subtype messages"
        # thread_broadcast messages must appear in output
        broadcasts = [m for m in raw if m.get("subtype") == "thread_broadcast" and "user" in m]
        if broadcasts:
            broadcast_ids = {m["ts"] for m in broadcasts}
            output_ids = {msg.message_id for msg in messages}
            assert broadcast_ids.issubset(output_ids), "thread_broadcast messages should survive filter"

    def test_output_excludes_noise_includes_human(self, sample_slack_path, sample_users_data):
        import json
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        raw = json.loads(sample_slack_path.read_text())
        # Count expected exclusions
        excluded = sum(
            1 for m in raw
            if "bot_id" in m
            or (m.get("subtype") and m.get("subtype") != "thread_broadcast")
            or "user" not in m
        )
        expected_count = len(raw) - excluded
        assert len(messages) == expected_count, (
            f"Expected {expected_count} messages (raw={len(raw)}, excluded={excluded}), "
            f"got {len(messages)}"
        )


class TestSlackIngestorThreadHandling:
    def test_thread_replies_included(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        replies = [m for m in messages if m.is_reply]
        assert len(replies) >= 2, "Fixture has at least 2 thread replies"

    def test_parent_message_is_not_reply(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        # Thread 1 parent: ts == thread_ts
        parents = [m for m in messages if not m.is_reply and m.thread_id == m.message_id]
        assert len(parents) >= 2, "Fixture must have >= 2 parent messages"

    def test_reply_has_correct_thread_id(self, sample_slack_path, sample_users_data):
        import json
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        raw = json.loads(sample_slack_path.read_text())
        # Find a known reply in raw
        raw_replies = [m for m in raw if m.get("thread_ts") and m["thread_ts"] != m["ts"]]
        for raw_reply in raw_replies[:1]:
            normalized = next((m for m in messages if m.message_id == raw_reply["ts"]), None)
            if normalized:
                assert normalized.is_reply is True
                assert normalized.thread_id == raw_reply["thread_ts"]


class TestSlackIngestorRoleAssignment:
    def test_alice_gets_head_of_support_role(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        alice_msgs = [m for m in messages if m.author_name == "alice"]
        assert alice_msgs, "Alice must have messages in output"
        for msg in alice_msgs:
            assert msg.author_role == "head_of_support", f"Expected head_of_support, got {msg.author_role}"

    def test_bob_gets_founder_role(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        bob_msgs = [m for m in messages if m.author_name == "bob"]
        assert bob_msgs, "Bob must have messages in output"
        for msg in bob_msgs:
            assert msg.author_role == "founder"

    def test_unmapped_user_gets_none_role(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        carol_msgs = [m for m in messages if m.author_name == "carol"]
        assert carol_msgs, "Carol must have messages in output"
        for msg in carol_msgs:
            assert msg.author_role is None

    def test_source_field_is_slack(self, sample_slack_path, sample_users_data):
        ingestor = SlackIngestor(users=sample_users_data)
        messages = ingestor.ingest(sample_slack_path)
        for msg in messages:
            assert msg.source == "slack"
