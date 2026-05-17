---
phase: 01-foundation
plan: "03"
subsystem: testing
tags: [pytest, json, fixtures, slack-export, test-data]

# Dependency graph
requires: []
provides:
  - "tests/fixtures/sample_slack.json — 20-message hand-crafted Slack export covering all ingestor edge cases"
  - "tests/fixtures/users.json — user map with U001=alice (Head of Support), U002=bob (Founder), U003=carol (Engineer)"
  - "tests/conftest.py — session-scoped pytest fixtures: sample_slack_data, sample_slack_path, sample_users_data"
affects:
  - 01-02-PLAN
  - 02-extraction

# Tech tracking
tech-stack:
  added:
    - "pytest (already in dev deps via pyproject.toml)"
  patterns:
    - "Session-scoped fixtures: all fixture loading uses scope='session' — file read once per test run"
    - "Dict-keyed users: sample_users_data returns dict[user_id, user_dict] matching SlackIngestor.__init__ contract"

key-files:
  created:
    - "tests/__init__.py"
    - "tests/fixtures/sample_slack.json"
    - "tests/fixtures/users.json"
    - "tests/conftest.py"
  modified: []

key-decisions:
  - "Thread_broadcast NOT filtered — included with user field so ingestor must preserve it (differs from bot_message and channel_join)"
  - "U003 (carol) included as engineer with no ROLE_MAP entry — tests author_role=None case without extra setup"
  - "20 messages chosen (above 12 minimum) — filler messages include a second pricing disagreement (trial period: 14 vs 30 days) giving Phase 2 an additional extraction target"
  - "sample_users_data returns dict[str,dict] (not list) — matches SlackIngestor.__init__ expected interface as documented in 01-01-SUMMARY.md"

patterns-established:
  - "Fixture-first authoring: write fixtures before the code under test to clarify which edge cases matter"
  - "session scope default: all data-loading fixtures are session-scoped unless a test explicitly needs isolation"

requirements-completed: [TEST-01, TEST-02, TEST-03]

# Metrics
duration: 2min
completed: 2026-05-17
---

# Phase 1 Plan 03: Test Fixture Authoring Summary

**20-message hand-crafted Slack export with pricing conflict thread, refund exception thread, bot/subtype noise, and thread_broadcast edge case, plus session-scoped pytest fixtures**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-05-17T12:28:19Z
- **Completed:** 2026-05-17T12:29:42Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- sample_slack.json with exactly 20 messages covering every ingestor edge case: pricing conflict (TEST-01), refund + annual exception (TEST-02), bot filter, subtype filter, thread_broadcast survival (TEST-03)
- users.json with three users (alice/bob/carol) including display_name, real_name, and title fields in profile
- conftest.py with three session-scoped fixtures: raw list, file path, and dict-keyed users map
- All fixture verification assertions pass — pricing conflict thread structure, refund reply, bot/subtype counts, thread_broadcast user field

## Fixture Message Breakdown

| Group | Messages | Count | Satisfies |
|-------|----------|-------|-----------|
| Pricing conflict thread | ts 1700000001, 1700000002 | 2 | TEST-01 |
| Refund rule + annual exception | ts 1700000010, 1700000011 | 2 | TEST-02 |
| Bot messages (bot_id filter) | ts 1700000020, 1700000021 | 2 | TEST-03 |
| System subtypes (channel_join/leave) | ts 1700000030, 1700000031 | 2 | TEST-03 |
| Off-topic human messages | ts 1700000040-1700000042 | 3 | TEST-03 (noise) |
| Thread_broadcast edge case | ts 1700000050 | 1 | TEST-03 (must survive) |
| Additional human conversation | ts 1700000060-1700000082 | 8 | filler + bonus extraction targets |
| **Total** | | **20** | |

## Task Commits

Each task was committed atomically:

1. **Task 1: Author sample_slack.json and users.json test fixtures** - `a1c6273` (feat)
2. **Task 2: pytest conftest.py with session-scoped fixtures** - `dbe66dd` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `tests/__init__.py` - Empty package marker
- `tests/fixtures/sample_slack.json` - 20-message Slack export fixture
- `tests/fixtures/users.json` - User map: U001=alice, U002=bob, U003=carol
- `tests/conftest.py` - Session-scoped pytest fixtures

## Decisions Made

- `thread_broadcast` subtype included with a `user` field — ingestor must distinguish it from `bot_message` and `channel_join`; plan 01-02 must check `subtype == 'thread_broadcast'` explicitly to avoid filtering it
- `U003` (carol) has no corresponding entry in ROLE_MAP — tests that `author_role=None` is set correctly without requiring extra fixture state
- Filler messages include a second pricing dispute (14-day vs 30-day trial) — gives Phase 2 extraction a second identifiable conflict without any plan changes

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None — no external service configuration required.

## Notes for Plan 01-02

**User IDs present in fixture:** U001, U002, U003

**Thread structures the ingestor must handle:**

| Field | Parent message | Reply message |
|-------|---------------|---------------|
| `ts` | unique | unique |
| `thread_ts` | equals own `ts` | equals parent `ts` |
| `parent_user_id` | absent | present |
| `reply_count` | present | absent |

**Bot/noise detection fields:**

- `bot_id` present + no `user` field → filter (messages E, F)
- `subtype` present AND subtype != `thread_broadcast` → filter (messages G, H)
- `subtype == 'thread_broadcast'` with `user` field → keep (message L)

**Field shapes for SlackIngestor:**

```python
# users.json dict keyed by user ID — as returned by sample_users_data fixture
{
  "U001": {
    "id": "U001",
    "name": "alice",
    "profile": {
      "display_name": "alice",
      "real_name": "Alice Chen",
      "title": "Head of Support"
    }
  }
}

# Message with thread context
{
  "type": "message",
  "user": "U001",
  "text": "...",
  "ts": "1700000001.000100",
  "thread_ts": "1700000001.000100",  # present on parent and all replies
  "reply_count": 1,                   # only on parent
  "parent_user_id": "U001"            # only on replies
}

# Bot message — no user field
{
  "type": "message",
  "bot_id": "B0001",
  "subtype": "bot_message",
  "text": "Build passed: main branch",
  "ts": "1700000020.000100"
}
```

**ROLE_MAP suggestion:** U001 (alice, Head of Support) → "support", U002 (bob, Founder) → "founder"; U003 (carol, Engineer) → not in map (tests author_role=None)

## Next Phase Readiness

- Plan 01-02 (SlackIngestor) can use `sample_slack_path` and `sample_users_data` fixtures directly
- All fixture edge cases documented above — ingestor implementation can be TDD'd against these messages
- Phase 2 (extraction) will have a bonus trial-period conflict (14 vs 30 days) at ts 1700000081/1700000082 in addition to the pricing conflict

---
*Phase: 01-foundation*
*Completed: 2026-05-17*

## Self-Check: PASSED

- tests/__init__.py: FOUND
- tests/fixtures/sample_slack.json: FOUND
- tests/fixtures/users.json: FOUND
- tests/conftest.py: FOUND
- a1c6273 (task 1 commit): FOUND
- dbe66dd (task 2 commit): FOUND
