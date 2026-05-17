from __future__ import annotations
from collections import defaultdict

from src.models.conflict import ConflictCandidate, ConflictGroup, TrustBreakdown
from src.models.extracted_rule import ExtractedRule

# CONFL-02: role weights by title heuristic
ROLE_WEIGHTS: dict[str, float] = {
    "founder": 1.0,
    "head_of": 0.8,   # prefix-matched: "head_of_support", "head_of_product", etc.
    "manager": 0.6,
    "lead": 0.5,
    "default": 0.3,
}

# CONFL-05: auto-resolve when top candidate exceeds this threshold
TRUST_THRESHOLD = 0.75

# Research open question resolution: singleton corroboration = 1.0 (no contradiction != no support)
SINGLETON_CORROBORATION = 1.0


def _role_weight(author_role: str | None, role_overrides: dict[str, str] | None = None, author_id: str | None = None) -> float:
    """Resolve role weight for a rule.

    Lookup order:
    1. role_overrides[author_id] if provided (CONFL-04 explicit config)
    2. ROLE_WEIGHTS prefix match on author_role string
    3. ROLE_WEIGHTS["default"] fallback
    """
    if role_overrides and author_id and author_id in role_overrides:
        return float(role_overrides[author_id])
    if author_role is None:
        return ROLE_WEIGHTS["default"]
    role_lower = author_role.lower()
    for key in ("founder", "head_of", "manager", "lead"):
        if key in role_lower:
            return ROLE_WEIGHTS[key]
    return ROLE_WEIGHTS["default"]


def _recency_score(timestamp: float, all_timestamps: list[float]) -> float:
    """Normalise timestamp to [0.0, 1.0]. Most recent message = 1.0."""
    if len(all_timestamps) <= 1:
        return 1.0
    min_ts = min(all_timestamps)
    max_ts = max(all_timestamps)
    if max_ts == min_ts:
        return 1.0
    return (timestamp - min_ts) / (max_ts - min_ts)


def _corroboration_score(rule: ExtractedRule, all_rules: list[ExtractedRule]) -> float:
    """Fraction of other rules in the group sharing at least one keyword with this rule.

    Normalised to [0.0, 1.0] as: matches / (total_rules - 1).
    Singleton groups return SINGLETON_CORROBORATION (1.0) by convention.
    """
    if len(all_rules) <= 1:
        return SINGLETON_CORROBORATION
    rule_kws = {k.lower() for k in rule.keywords}
    matches = sum(
        1 for r in all_rules
        if r is not rule and bool({k.lower() for k in r.keywords} & rule_kws)
    )
    return matches / (len(all_rules) - 1)


def compute_trust(
    rule: ExtractedRule,
    all_rules_in_group: list[ExtractedRule],
    role_overrides: dict[str, float] | None = None,
) -> TrustBreakdown:
    """Compute trust breakdown for a rule within its conflict group.

    Formula (CONFL-02):
        total = (recency x 0.4) + (role_weight x 0.4) + (corroboration x 0.2)
    All inputs normalised to [0.0, 1.0] before applying weights.
    """
    timestamps = [r.timestamp for r in all_rules_in_group]
    recency = _recency_score(rule.timestamp, timestamps)
    role = _role_weight(rule.author_role, role_overrides, rule.author_id)
    corroboration = _corroboration_score(rule, all_rules_in_group)

    recency_component = round(recency * 0.4, 4)
    role_component = round(role * 0.4, 4)
    corroboration_component = round(corroboration * 0.2, 4)
    total_score = round(recency_component + role_component + corroboration_component, 4)

    return TrustBreakdown(
        recency_component=recency_component,
        role_component=role_component,
        corroboration_component=corroboration_component,
        total_score=total_score,
    )


def group_by_keyword(rules: list[ExtractedRule]) -> list[list[ExtractedRule]]:
    """Return groups of rules that share at least one keyword AND the same scope.

    Scope guard (EXTR-04/CONFL-01): rules sharing a keyword but with different scopes
    are NOT grouped together — this prevents phantom conflicts.

    Only groups with >= 2 rules are returned (single-rule groups have no conflict).
    """
    groups: list[list[ExtractedRule]] = []
    assigned: set[int] = set()

    for i, rule_a in enumerate(rules):
        if i in assigned:
            continue
        group = [rule_a]
        assigned.add(i)
        kws_a = {k.lower() for k in rule_a.keywords}

        for j, rule_b in enumerate(rules):
            if j <= i or j in assigned:
                continue
            kws_b = {k.lower() for k in rule_b.keywords}
            if kws_a & kws_b and rule_a.scope == rule_b.scope:
                group.append(rule_b)
                assigned.add(j)

        if len(group) > 1:
            groups.append(group)

    return groups


class ConflictResolver:
    """Groups extracted rules by keyword/scope overlap and computes trust scores.

    Pure Python — no LLM calls. Fully testable with ExtractedRule fixtures.
    """

    def __init__(self, role_overrides: dict[str, float] | None = None) -> None:
        self._role_overrides = role_overrides or {}

    def resolve(self, rules: list[ExtractedRule]) -> list[ConflictGroup]:
        """Detect conflicts, score candidates, and set resolution_status.

        Returns one ConflictGroup per conflict. Groups with a top candidate
        exceeding TRUST_THRESHOLD are AUTO_RESOLVED; others are HUMAN_REQUIRED.
        """
        conflict_groups: list[ConflictGroup] = []

        for rule_group in group_by_keyword(rules):
            candidates: list[ConflictCandidate] = []
            for rule in rule_group:
                trust = compute_trust(rule, rule_group, self._role_overrides)
                candidates.append(ConflictCandidate(rule=rule, trust=trust))

            # Sort by total_score descending for display
            candidates.sort(key=lambda c: c.trust.total_score, reverse=True)
            top_score = candidates[0].trust.total_score

            if top_score > TRUST_THRESHOLD:
                status = "AUTO_RESOLVED"
                winning_rule: ExtractedRule | None = candidates[0].rule
            else:
                status = "HUMAN_REQUIRED"
                winning_rule = None

            # Use the shared keyword as topic_keyword (first keyword of winning/top candidate)
            topic_kw = candidates[0].rule.keywords[0] if candidates[0].rule.keywords else "unknown"

            conflict_groups.append(
                ConflictGroup(
                    topic_keyword=topic_kw,
                    candidates=candidates,
                    resolution_status=status,  # type: ignore[arg-type]
                    winning_rule=winning_rule,
                )
            )

        return conflict_groups
