from __future__ import annotations
import pytest
from src.models.extracted_rule import ExtractedRule
from src.conflict.resolver import ConflictResolver, TRUST_THRESHOLD, compute_trust, group_by_keyword


def make_rule(
    content: str,
    keywords: list[str],
    scope: str,
    source_ts: str,
    author_id: str,
    author_role: str | None,
    timestamp: float,
    channel: str = "general",
) -> ExtractedRule:
    return ExtractedRule(
        content=content,
        keywords=keywords,
        scope=scope,
        source_ts=source_ts,
        author_id=author_id,
        author_role=author_role,
        channel=channel,
        timestamp=timestamp,
    )


class TestConflictDetection:
    def test_detects_pricing_conflict(self) -> None:
        """The fixture's pricing conflict (500 vs 450) must produce one conflict group."""
        r1 = make_rule(
            "Enterprise plan is $500/month",
            ["pricing", "enterprise"],
            "enterprise pricing",
            "1700000001.000100",
            "U001",
            "head_of_support",
            1700000001.0,
        )
        r2 = make_rule(
            "Enterprise plan is $450/month",
            ["pricing", "enterprise"],
            "enterprise pricing",
            "1700000002.000100",
            "U002",
            "founder",
            1700000002.0,
        )
        resolver = ConflictResolver()
        groups = resolver.resolve([r1, r2])

        assert len(groups) == 1
        assert groups[0].topic_keyword in {"pricing", "enterprise"}
        assert len(groups[0].candidates) == 2

    def test_no_phantom_conflict_different_scope(self) -> None:
        """Rules sharing a keyword but with different scopes must NOT be grouped."""
        r1 = make_rule(
            "Enterprise refund window is 30 days",
            ["refund", "enterprise"],
            "enterprise refunds",
            "1700000010.000100",
            "U001",
            "head_of_support",
            1700000010.0,
        )
        r2 = make_rule(
            "Free-tier refund window is 14 days",
            ["refund", "free-tier"],
            "free-tier refunds",
            "1700000011.000100",
            "U002",
            "founder",
            1700000011.0,
        )
        resolver = ConflictResolver()
        groups = resolver.resolve([r1, r2])

        assert len(groups) == 0  # Scope mismatch prevents grouping

    def test_no_conflict_for_single_rule(self) -> None:
        """A single extracted rule produces no conflict groups."""
        r1 = make_rule(
            "Priority SLA is 2 hours for P1",
            ["sla", "priority"],
            "support sla",
            "1700000060.000100",
            "U001",
            "head_of_support",
            1700000060.0,
        )
        resolver = ConflictResolver()
        groups = resolver.resolve([r1])
        assert len(groups) == 0


class TestTrustScoring:
    def test_trust_score_in_valid_range(self) -> None:
        """All trust score components and total must be in [0.0, 1.0]."""
        r1 = make_rule("Rule A", ["pricing"], "enterprise pricing", "1700000001.000100", "U001", "head_of_support", 1700000001.0)
        r2 = make_rule("Rule B", ["pricing"], "enterprise pricing", "1700000002.000100", "U002", "founder", 1700000002.0)

        trust = compute_trust(r1, [r1, r2])

        assert 0.0 <= trust.recency_component <= 0.4
        assert 0.0 <= trust.role_component <= 0.4
        assert 0.0 <= trust.corroboration_component <= 0.2
        assert 0.0 <= trust.total_score <= 1.0

    def test_founder_beats_head_of_support_on_role_component(self) -> None:
        """Founder (1.0) has higher role weight than head_of (0.8)."""
        r1 = make_rule("Rule A", ["pricing"], "enterprise pricing", "1700000001.000100", "U001", "head_of_support", 1700000001.0)
        r2 = make_rule("Rule B", ["pricing"], "enterprise pricing", "1700000002.000100", "U002", "founder", 1700000002.0)

        trust_head = compute_trust(r1, [r1, r2])
        trust_founder = compute_trust(r2, [r1, r2])

        assert trust_founder.role_component > trust_head.role_component

    def test_most_recent_message_has_highest_recency(self) -> None:
        """Rule with the highest timestamp gets recency_component = 0.4."""
        r1 = make_rule("Older rule", ["pricing"], "enterprise pricing", "1700000001.000100", "U001", None, 1700000001.0)
        r2 = make_rule("Newer rule", ["pricing"], "enterprise pricing", "1700000050.000100", "U002", None, 1700000050.0)

        trust_older = compute_trust(r1, [r1, r2])
        trust_newer = compute_trust(r2, [r1, r2])

        assert trust_newer.recency_component > trust_older.recency_component
        assert trust_newer.recency_component == pytest.approx(0.4, abs=0.001)

    def test_auto_resolves_when_top_score_exceeds_threshold(self) -> None:
        """ConflictGroup is AUTO_RESOLVED when top candidate score > 0.75."""
        # founder + most recent + corroborated -> likely to exceed 0.75
        r1 = make_rule("Rule A", ["pricing"], "enterprise pricing", "1700000001.000100", "U001", "head_of_support", 1700000001.0)
        r2 = make_rule("Rule B", ["pricing"], "enterprise pricing", "1700000099.000100", "U002", "founder", 1700000099.0)

        resolver = ConflictResolver()
        groups = resolver.resolve([r1, r2])

        assert len(groups) == 1
        group = groups[0]
        top_score = group.candidates[0].trust.total_score
        if top_score > TRUST_THRESHOLD:
            assert group.resolution_status == "AUTO_RESOLVED"
            assert group.winning_rule is not None
        else:
            assert group.resolution_status == "HUMAN_REQUIRED"
            assert group.winning_rule is None

    def test_role_override_applied_when_user_id_matches(self) -> None:
        """Explicit role_overrides dict overrides title-based weight for matching user IDs."""
        r1 = make_rule("Rule A", ["pricing"], "enterprise pricing", "1700000001.000100", "U001", "head_of_support", 1700000001.0)
        r2 = make_rule("Rule B", ["pricing"], "enterprise pricing", "1700000002.000100", "U002", "founder", 1700000002.0)

        # Override U002 (founder=1.0) to 0.1 -- should lower its role component
        resolver_with_override = ConflictResolver(role_overrides={"U002": 0.1})
        resolver_without = ConflictResolver()

        groups_override = resolver_with_override.resolve([r1, r2])
        groups_plain = resolver_without.resolve([r1, r2])

        # Find U002's trust in both cases
        def get_trust(groups, author_id):
            for g in groups:
                for c in g.candidates:
                    if c.rule.author_id == author_id:
                        return c.trust
            return None

        trust_override = get_trust(groups_override, "U002")
        trust_plain = get_trust(groups_plain, "U002")

        assert trust_override is not None
        assert trust_plain is not None
        assert trust_override.role_component < trust_plain.role_component
