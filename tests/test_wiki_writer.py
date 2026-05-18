"""Tests for WikiWriter — all use tmp_path; no real filesystem side effects."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.models.skill import Skill
from src.wiki.writer import WikiWriter


# ---------------------------------------------------------------------------
# Shared fixture
# ---------------------------------------------------------------------------

@pytest.fixture()
def sample_skill() -> Skill:
    return Skill(
        skill_name="refund_policy",
        version=1,
        confidence_score=0.87,
        source_count=3,
        summary="This skill governs how refunds are processed for customer orders.",
        decision_rules=[
            "Refunds must be approved within 48 hours of request.",
            "Refunds over $100 require manager sign-off.",
        ],
        conflicts_resolved=1,
        source_urls=["1700000001.000100", "1700000002.000200", "1700000003.000300"],
        scope="customer_support",
    )


# ---------------------------------------------------------------------------
# Test 1: write_skill_page creates the file
# ---------------------------------------------------------------------------

def test_write_skill_page_creates_file(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    page_path = writer.write_skill_page(sample_skill)
    assert page_path.exists(), f"Expected page at {page_path}"


# ---------------------------------------------------------------------------
# Test 2: write_skill_page contains required WIKI-01 fields
# ---------------------------------------------------------------------------

def test_write_skill_page_contains_required_fields(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    page_path = writer.write_skill_page(sample_skill)
    content = page_path.read_text(encoding="utf-8")

    assert str(sample_skill.confidence_score) in content or "0.87" in content
    assert str(sample_skill.version) in content
    assert str(sample_skill.source_count) in content
    assert sample_skill.summary in content
    assert sample_skill.decision_rules[0] in content


# ---------------------------------------------------------------------------
# Test 3: write_skill_page contains all source URLs
# ---------------------------------------------------------------------------

def test_write_skill_page_contains_source_urls(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    page_path = writer.write_skill_page(sample_skill)
    content = page_path.read_text(encoding="utf-8")

    for url in sample_skill.source_urls:
        assert url in content, f"Expected source URL {url!r} in page content"


# ---------------------------------------------------------------------------
# Test 4: update_index appends the skill entry
# ---------------------------------------------------------------------------

def test_update_index_appends_entry(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    writer.update_index(sample_skill)

    content = writer.index_path.read_text(encoding="utf-8")
    expected = f"- [{sample_skill.skill_name}](processes/{sample_skill.skill_name}.md)"
    assert expected in content


# ---------------------------------------------------------------------------
# Test 5: update_index is idempotent (no duplicate entries)
# ---------------------------------------------------------------------------

def test_update_index_is_idempotent(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    writer.update_index(sample_skill)
    writer.update_index(sample_skill)

    content = writer.index_path.read_text(encoding="utf-8")
    expected = f"- [{sample_skill.skill_name}](processes/{sample_skill.skill_name}.md)"
    assert content.count(expected) == 1, (
        f"Entry should appear exactly once but appeared {content.count(expected)} times"
    )


# ---------------------------------------------------------------------------
# Test 6: append_log creates the log file and contains skill_name
# ---------------------------------------------------------------------------

def test_append_log_creates_entry(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    writer.append_log(sample_skill)

    assert writer.log_path.exists(), "log.md should be created by append_log()"
    content = writer.log_path.read_text(encoding="utf-8")
    assert sample_skill.skill_name in content


# ---------------------------------------------------------------------------
# Test 7: append_log accumulates entries across multiple calls
# ---------------------------------------------------------------------------

def test_append_log_accumulates(tmp_path: Path, sample_skill: Skill) -> None:
    writer = WikiWriter(wiki_dir=tmp_path)
    writer.append_log(sample_skill)
    writer.append_log(sample_skill)

    content = writer.log_path.read_text(encoding="utf-8")
    lines = [line for line in content.splitlines() if line.strip()]
    assert len(lines) == 2, f"Expected 2 log entries but found {len(lines)}"
