# tests/test_skill_compiler.py
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.models.conflict import ConflictCandidate, ConflictGroup, TrustBreakdown
from src.models.extracted_rule import ExtractedRule
from src.models.skill import Skill
from src.pipeline.skill_compiler import SkillCompiler
from src.storage.store import load_skill, save_skill


def make_mock_client(skill: Skill) -> MagicMock:
    """Return a mock Anthropic client whose messages.parse() returns a fixed Skill."""
    mock_response = MagicMock()
    mock_response.parsed_output = skill
    mock_client = MagicMock()
    mock_client.messages.parse.return_value = mock_response
    return mock_client


def make_rule(
    content: str = "Default rule content.",
    source_ts: str = "1700000001.000100",
    scope: str = "enterprise pricing",
    author_id: str = "U001",
) -> ExtractedRule:
    return ExtractedRule(
        content=content,
        keywords=["pricing", "enterprise"],
        scope=scope,
        source_ts=source_ts,
        author_id=author_id,
        author_role="head_of_support",
        channel="general",
        timestamp=float(source_ts),
    )


def make_trust(total_score: float = 0.8) -> TrustBreakdown:
    return TrustBreakdown(
        recency_component=0.32,
        role_component=0.32,
        corroboration_component=0.16,
        total_score=total_score,
    )


def make_valid_skill(**overrides) -> Skill:
    defaults = dict(
        skill_name="enterprise_pricing",
        version=1,
        confidence_score=0.8,
        source_count=2,
        summary="This skill governs enterprise pricing decisions.",
        decision_rules=["Enterprise plan is $500/month.", "Discounts require director approval."],
        conflicts_resolved=1,
        source_urls=["1700000001.000100", "1700000002.000100"],
        scope="enterprise pricing",
    )
    defaults.update(overrides)
    return Skill(**defaults)


class TestSkillCompiler:
    def test_compile_returns_skill_instance(self) -> None:
        """mock returns a valid Skill; assert isinstance(result, Skill)."""
        expected_skill = make_valid_skill()
        mock_client = make_mock_client(expected_skill)
        compiler = SkillCompiler(client=mock_client)

        rule = make_rule()
        result = compiler.compile(rules=[rule], conflict_groups=[])

        assert isinstance(result, Skill)

    def test_compile_calls_messages_parse_once(self) -> None:
        """messages.parse() is called exactly once per compile() call."""
        expected_skill = make_valid_skill()
        mock_client = make_mock_client(expected_skill)
        compiler = SkillCompiler(client=mock_client)

        rule = make_rule()
        compiler.compile(rules=[rule], conflict_groups=[])

        mock_client.messages.parse.assert_called_once()

    def test_compile_confidence_score_from_winning_candidates(self) -> None:
        """Two AUTO_RESOLVED groups with known trust scores; confidence == their mean."""
        rule1 = make_rule(source_ts="1700000001.000100", content="Rule one.")
        rule2 = make_rule(source_ts="1700000002.000100", content="Rule two.")

        trust1 = make_trust(total_score=0.8)
        trust2 = make_trust(total_score=0.6)

        group1 = ConflictGroup(
            topic_keyword="pricing",
            candidates=[ConflictCandidate(rule=rule1, trust=trust1)],
            resolution_status="AUTO_RESOLVED",
            winning_rule=rule1,
        )
        group2 = ConflictGroup(
            topic_keyword="enterprise",
            candidates=[ConflictCandidate(rule=rule2, trust=trust2)],
            resolution_status="AUTO_RESOLVED",
            winning_rule=rule2,
        )

        expected_mean = round((0.8 + 0.6) / 2, 4)  # 0.7
        expected_skill = make_valid_skill(confidence_score=expected_mean)
        mock_client = make_mock_client(expected_skill)
        compiler = SkillCompiler(client=mock_client)

        result = compiler.compile(rules=[rule1, rule2], conflict_groups=[group1, group2])

        # The compiler passes the computed confidence_score in the prompt; mock returns fixed skill
        # Verify the compiler correctly computed the score to pass to LLM
        call_kwargs = mock_client.messages.parse.call_args
        user_content = call_kwargs.kwargs["messages"][0]["content"]
        assert f"{expected_mean}" in user_content or str(expected_mean) in user_content

    def test_compile_source_urls_from_rules(self) -> None:
        """rules with known source_ts values; the prompt includes those source_urls."""
        rule1 = make_rule(source_ts="1700000001.000100", content="Rule one.")
        rule2 = make_rule(source_ts="1700000002.000100", content="Rule two.")

        expected_skill = make_valid_skill(
            source_urls=["1700000001.000100", "1700000002.000100"]
        )
        mock_client = make_mock_client(expected_skill)
        compiler = SkillCompiler(client=mock_client)

        result = compiler.compile(rules=[rule1, rule2], conflict_groups=[])

        # Verify both source_ts values are included in the prompt
        call_kwargs = mock_client.messages.parse.call_args
        user_content = call_kwargs.kwargs["messages"][0]["content"]
        assert "1700000001.000100" in user_content
        assert "1700000002.000100" in user_content

    def test_compile_conflict_count_only_auto_resolved(self) -> None:
        """conflicts_resolved counts only AUTO_RESOLVED groups, not HUMAN_REQUIRED."""
        rule1 = make_rule(source_ts="1700000001.000100", content="Auto resolved rule.")
        rule2 = make_rule(source_ts="1700000002.000100", content="Human required rule.")

        trust = make_trust(total_score=0.9)

        auto_group = ConflictGroup(
            topic_keyword="pricing",
            candidates=[ConflictCandidate(rule=rule1, trust=trust)],
            resolution_status="AUTO_RESOLVED",
            winning_rule=rule1,
        )
        human_group = ConflictGroup(
            topic_keyword="refunds",
            candidates=[
                ConflictCandidate(rule=rule1, trust=trust),
                ConflictCandidate(rule=rule2, trust=make_trust(total_score=0.85)),
            ],
            resolution_status="HUMAN_REQUIRED",
            winning_rule=None,
        )

        expected_skill = make_valid_skill(conflicts_resolved=1)
        mock_client = make_mock_client(expected_skill)
        compiler = SkillCompiler(client=mock_client)

        result = compiler.compile(
            rules=[rule1], conflict_groups=[auto_group, human_group]
        )

        # The prompt should reflect conflicts_resolved=1 (only AUTO_RESOLVED counted)
        call_kwargs = mock_client.messages.parse.call_args
        user_content = call_kwargs.kwargs["messages"][0]["content"]
        assert "Conflicts resolved (fixed, copy exactly): 1" in user_content

    def test_save_and_load_skill_roundtrip(self, tmp_path: Path) -> None:
        """create a Skill, save_skill(), load_skill(); assert loaded == original."""
        original = make_valid_skill(
            skill_name="roundtrip_test",
            version=3,
            confidence_score=0.75,
            source_count=5,
            summary="Roundtrip test skill.",
            decision_rules=["First rule.", "Second rule."],
            conflicts_resolved=2,
            source_urls=["1700000001.000100", "1700000002.000100"],
            scope="refund policy",
        )
        skills_dir = tmp_path / "skills"

        saved_path = save_skill(original, skills_dir)

        assert saved_path.exists()
        assert saved_path.name == "roundtrip_test.json"

        loaded = load_skill(saved_path)

        assert loaded == original
