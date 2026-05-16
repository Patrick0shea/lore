# Pitfalls Research

**Domain:** LLM-powered knowledge extraction / business rule compiler (CLI)
**Researched:** 2026-05-16
**Confidence:** MEDIUM — core LLM pitfalls verified via official Anthropic docs + recent papers; Slack format pitfalls verified via official Slack docs; trust-score heuristic pitfalls are training-data-informed with supporting research.

---

## Critical Pitfalls

### Pitfall 1: Schema Compliance Mistaken for Semantic Correctness

**What goes wrong:**
The extractor prompt returns perfectly structured, schema-valid JSON — every field present, types correct — but the extracted rules themselves are wrong. The team sees zero parse failures and concludes extraction is working. Semantic errors are invisible until a human audits the output.

**Why it happens:**
Claude's structured outputs (now in public beta as of November 2025) guarantee JSON schema compliance through constrained decoding. The model literally cannot produce schema-violating tokens. This is genuinely useful. But Anthropic explicitly states: "Anthropic guarantees that the model's output will adhere to a specified format, not that any output will be 100% accurate." Teams conflate "valid JSON returned" with "correct extraction." The schema cannot express "the rule is accurate" — only "the field exists with the right type.

**How to avoid:**
Build a separate evaluation layer that checks semantic correctness, not just structural validity. For each extracted rule: verify it traces back to source message text (include `source_ts` or `source_message_id` in the schema), and spot-check 10% of output manually during development. Never measure "success rate" as "parse success rate" — measure it as "rules verified against source text."

**Warning signs:**
- Tests only assert that output parses as JSON
- No field in the output schema references the source message(s) the rule came from
- The extractor prompt contains "be conservative" but no grounding instruction ("only extract claims made explicitly in the provided text")

**Phase to address:** Phase 1 — include `source_ts` in the RawRule schema from day one; add a spot-check eval fixture alongside the test suite.

---

### Pitfall 2: Prompt Induces Rule Invention From Contextual Inference

**What goes wrong:**
The LLM extracts rules that are plausible inferences from the conversation rather than explicit claims made in the text. For example, if a founder says "we always do same-day refunds," the model may also extract "refunds are unconditional" as a rule — a reasonable inference, but not something anyone said. The extracted knowledge base fills up with implied policies that were never stated.

**Why it happens:**
LLMs are trained to be helpful and complete. When asked to extract rules, the model's default behavior is to surface everything useful, including inferences. The 2025 BREX benchmark (2,855 annotated rules from 409 business documents) found that reasoning-optimized models struggle specifically with abstraction-induced precision loss: in high-complexity documents, models reify discourse connectors and implicit conclusions into spurious explicit rules. The instruction "be conservative, don't invent rules" is underspecified — "invent" is ambiguous to the model.

**How to avoid:**
Replace vague conservatism instructions with grounding constraints: "Only extract rules that are directly stated as claims in the provided messages. Do not infer, generalize, or extend beyond what a speaker explicitly claimed. If you are uncertain whether something was stated directly, omit it." Add a `confidence` enum field to the output schema (`"explicit" | "inferred"`) so inferred rules are flagged rather than silently included. Filter `inferred` rules to a separate review queue rather than auto-including them.

**Warning signs:**
- Extracted rules contain modal verbs ("should", "would", "typically") when source messages used declarative statements ("we do")
- Number of extracted rules is significantly higher than the number of message chunks containing clear statements
- Rules appear that cannot be found as explicit statements when the source message is re-read

**Phase to address:** Phase 1 — add `confidence: "explicit" | "inferred"` to RawRule schema; add a test fixture with messages that include clear inferences to verify the prompt rejects them.

---

### Pitfall 3: Trust Score Role-Weight Heuristic Fails Silently on Title Ambiguity

**What goes wrong:**
The role_weight heuristic (`founder: 1.0`, `head_of: 0.8`, `manager: 0.6`, `lead: 0.5`, `default: 0.3`) assumes job titles in Slack user profiles are reliable, unambiguous, and present. In practice: many users have no title set, titles are self-assigned, and the same keyword means different things across industries (e.g., "Executive" is entry-level in some geographies; "Lead" is senior in engineering but junior in sales). The heuristic silently assigns `default: 0.3` to everyone with an unusual or absent title, systematically under-weighting domain experts whose opinions should count most.

**Why it happens:**
The Slack export `users.json` file contains a `profile.title` field that is optional and user-editable. There is no canonical role taxonomy in Slack — titles are freeform strings. The trust score then operates on keyword-matched substrings of these strings, which is brittle. Industry research confirms that keyword-based title classification fails for geographic variation, level creep, and acronym ambiguity (CMO = Chief Medical Officer in healthcare vs. Chief Marketing Officer elsewhere).

**How to avoid:**
Make role-weight assignment visible and correctable. Log which role_weight was assigned to each speaker and why, so the operator can see and fix miscategorizations. Add an override mechanism: a config file where operators can manually assign role_weights to specific Slack user IDs. Never let the heuristic be a black box. Additionally, normalize title strings before matching: lowercase, strip punctuation, and log "no title found" separately from "title found but unmapped."

**Warning signs:**
- All trust scores cluster near 0.3 + 0.4 (recency) = 0.7, suggesting most speakers are hitting the default weight
- A known founder or department head has their rules flagged as HUMAN_REQUIRED because their title wasn't in the profile
- The CLI output shows no role_weight column — operator has no visibility into how the score was derived

**Phase to address:** Phase 1 — emit role_weight as a field in the conflict report output; add an operator config for manual user-to-weight overrides.

---

### Pitfall 4: Keyword Grouping Creates Phantom Conflicts and Misses Real Ones Simultaneously

**What goes wrong:**
The conflict grouping step uses keyword matching to cluster rules that might contradict each other. This simultaneously produces two failure modes: (1) rules about "refunds" and "return policy" are grouped separately even though they contradict each other (false negative — missed conflict), and (2) rules about "pricing for enterprise accounts" and "pricing for small accounts" are grouped together and flagged as conflicting even though they apply to different contexts (false positive — phantom conflict).

**Why it happens:**
Keyword matching is context-blind. The same word "pricing" appears in rules with completely different applicability scope. The project correctly identifies this as a known limitation ("keyword-based grouping may miss semantic similarity") but the failure mode is worse than acknowledged: it is not just about recall (missing semantic similarity) — it also harms precision (grouping semantically unrelated rules that share surface keywords).

**How to avoid:**
Add an applicability scope field to extracted rules (`scope: "enterprise" | "SMB" | "all" | "unknown"`). Before flagging two rules as conflicting, verify they share the same scope. Rules with non-overlapping scopes are not conflicts — they are specializations. This is a prompt-level fix: add scope extraction to the extractor prompt in Phase 1. Phase 2 can upgrade grouping to embeddings, but the scope field prevents the worst phantom conflicts even with keyword matching.

**Warning signs:**
- Conflict reports contain rules that are clearly about different customer segments or contexts but are grouped together
- Two rules with identical keywords but different scope qualifiers ("for enterprise", "for free accounts") are flagged as conflicting
- Human reviewers consistently mark flagged conflicts as "not actually a conflict" during manual validation

**Phase to address:** Phase 1 — add `scope` field to RawRule schema; add a conflict grouping step that filters by scope before flagging.

---

### Pitfall 5: Slack Export Thread Replies Are Invisible Without Explicit Handling

**What goes wrong:**
Threaded replies in Slack exports are not automatically included in the main channel message array. The channel's JSON file contains top-level messages; replies live under `thread_ts` and may be in a separate replies structure or absent entirely depending on how the export was generated. A rule stated in a reply thread — often the most specific and authoritative clarification — is never seen by the extractor.

**Why it happens:**
Slack exports structure data as one JSON file per channel per day. Top-level messages appear in the main array. Threaded replies may appear inline (in older export formats) or be completely absent and require the `conversations.replies` API to retrieve — but Phase 1 uses offline exports, not the live API. The official Slack docs confirm: "Threaded replies are also identified by comparing the `thread_ts` and `ts` values. If they are different, the message is a reply." Developers unfamiliar with this format assume all messages are in the main array.

**How to avoid:**
During ingestion, explicitly detect and follow thread structures. When a message has `thread_ts != ts`, it is a reply — process it as a child of the parent message, preserving the full conversational context. When a message has `reply_count > 0`, mark it as having replies and check whether those replies are present in the export. If replies are absent (they may be in a separate file or missing due to plan limitations), log a warning rather than silently proceeding. Include `thread_ts` in the normalized RawMessage record so the extractor can be aware of conversational context.

**Warning signs:**
- Extracted rules never reference a reply in a thread, only top-level messages
- The ingestion step processes messages by iterating the top-level array without checking for `thread_ts`
- Test fixtures only contain top-level messages with no threading

**Phase to address:** Phase 1 — ingest step must explicitly handle `thread_ts`; add at least one threaded-reply fixture to the test suite.

---

### Pitfall 6: Bot and System Messages Poison the Extraction Input

**What goes wrong:**
Slack exports contain a large proportion of non-human messages: bot messages, system messages (user joined, channel renamed), Slackbot notifications, and integration posts. These are included in the message array by default. The extractor prompt receives them as input and either hallucinates rules from them ("our standup bot says...") or wastes tokens processing noise that returns no rules but still incurs API cost and latency.

**Why it happens:**
Message subtypes in Slack exports include `bot_message`, `channel_join`, `channel_leave`, `channel_archive`, `file_share`, and others. Messages sent by apps do not always have an explicit subtype and must be detected by checking for a `bot_id` field or `subtype` field. Developers who do not read the Slack export documentation assume all messages in the array are from human users.

**How to avoid:**
During ingestion, filter out non-human messages before passing to the extractor. The filtering rule: exclude any message where `subtype` is present (unless `subtype == "thread_broadcast"`, which is a legitimate reply reposted to the channel), or where `bot_id` is present, or where the `user` field is absent. Log filtered-out message counts so the operator can see how much of the export was noise. This filter should be part of the ingestion step, not the extraction step, so the LLM never sees bot content.

**Warning signs:**
- Message count before filtering equals message count after processing (no filtering applied)
- Extracted rules reference standup bots, CI/CD notifications, or calendar reminders
- The `user` field is not checked during ingestion normalization

**Phase to address:** Phase 1 — add an explicit filter step in the ingestion pipeline with a logged noise ratio.

---

### Pitfall 7: Recency Bias in Trust Score Ignores Rule Supersession Context

**What goes wrong:**
The recency component of the trust score (`recency * 0.4`) assumes that newer = more authoritative. In practice, an old rule stated by a founder in an early policy discussion may be more authoritative than a recent message where a junior employee mentions the same topic without awareness of the original policy. The trust score auto-resolves in favor of the recent low-authority message.

**Why it happens:**
The recency heuristic is a reasonable prior — policies do change over time. But it breaks down when a high-authority speaker establishes a policy and a low-authority speaker later mentions it in a different context. The trust formula `(recency * 0.4) + (role_weight * 0.4) + (corroboration * 0.2)` can yield: `(1.0 * 0.4) + (0.3 * 0.4) + (0.0 * 0.2) = 0.52` for a recent default-role message vs. `(0.5 * 0.4) + (1.0 * 0.4) + (0.0 * 0.2) = 0.60` for an older founder message — the founder wins here, but only by a small margin, and if the junior message also has corroboration (two juniors discussed it recently), it flips to `0.4 + 0.12 + 0.2 = 0.72` vs. `0.2 + 0.4 + 0.0 = 0.60`. The heuristic has no concept of "this rule was established authoritatively and is being referenced, not superseded."

**How to avoid:**
Treat the 0.75 threshold conservatively in Phase 1 — flag HUMAN_REQUIRED more often rather than less. Do not tune the threshold down to auto-resolve more conflicts. Build the conflict report to show the full score breakdown (`recency: X, role_weight: Y, corroboration: Z`) so human reviewers can override clearly. Recognize that the trust score is a triage filter, not a decision maker — its job is to surface confident cases, not to decide all cases.

**Warning signs:**
- Auto-resolved conflicts where the winning rule comes from a low-authority source
- The CLI output shows a conflict was auto-resolved without displaying which rule won and why
- Operators report that auto-resolved rules are wrong more than 20% of the time on manual audit

**Phase to address:** Phase 1 — show full score breakdown in conflict report output; err toward HUMAN_REQUIRED rather than auto-resolve when in doubt.

---

### Pitfall 8: Context Window "Lost in the Middle" on Large Channel Exports

**What goes wrong:**
When ingesting a channel with many messages in a single extraction batch, rules stated in the middle of the message sequence are systematically under-extracted or missed. Rules at the beginning and end of the prompt are reliably captured; middle content degrades. This is not a theoretical concern — the ICML 2025 NoLiMa benchmark found 11 of 13 LLMs dropped below 50% baseline at 32K tokens when pattern matching was unavailable.

**Why it happens:**
LLMs exhibit primacy and recency bias — attention weights the start and end of context more heavily than the middle. This is a known property of transformer architectures, not a prompt design failure. The issue is compounded when messages in the middle contain the most important policy discussions (e.g., a long debate about refund policy in the middle of a channel history).

**How to avoid:**
For Phase 1 (hundreds of messages, small scale), chunk the input into small batches of 10-20 messages maximum per extraction call. This avoids the middle-of-context problem entirely. Add explicit chunk boundaries in the prompt: "These are messages 10-20 of 100 total. Extract only rules stated in these messages." Do not attempt to pass the entire export as one context. Even though Claude Sonnet's context window is large, effective extraction quality degrades well before the limit is reached.

**Warning signs:**
- Extraction passes entire channel history as a single prompt
- No chunking strategy is documented or implemented
- Messages from early and late in the channel history appear in output but middle-period messages never yield rules

**Phase to address:** Phase 1 — implement chunking in the extractor as a core design decision, not a later optimization.

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| No source attribution on extracted rules | Simpler schema | Cannot verify rules against source; hallucinations are undetectable; conflicts cannot be traced | Never — add `source_ts` from day one |
| Keyword conflict grouping only | Fast to implement | False positives flood HUMAN_REQUIRED queue; real conflicts missed due to synonym mismatch | Phase 1 only if scope field is added to reduce false positives |
| Freeform title matching for role_weight | No setup required | Silent miscategorization; founders with unusual titles get `default: 0.3`; trust scores are wrong | Phase 1 only if operator override config exists |
| Single extraction pass (no re-prompting on failure) | Simpler code | Structured output failures from refusals or max_tokens are silently dropped | Never — always check `stop_reason` and handle non-normal exits |
| No noise filtering before extraction | Fewer ingestion steps | Bot messages and system events passed to LLM; wasted tokens; potential hallucinated rules | Never — filter bots and system messages at ingestion |

---

## Integration Gotchas

Common mistakes when connecting to external services.

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Claude Structured Outputs (beta) | Treating schema compliance as semantic correctness | Schema guarantees format only; validate rule content against source text separately |
| Claude Structured Outputs (beta) | Not handling `stop_reason: "refusal"` | Check `stop_reason` on every response; safety refusals return non-conforming output despite the guarantee |
| Claude Structured Outputs (beta) | Schemas deeper than 3 levels of nesting | Flatten schema; deeply nested schemas hit complexity limits and return `400 Schema too complex` |
| Slack export JSON | Assuming all messages are in top-level array | Thread replies use `thread_ts`; check and process them explicitly |
| Slack export JSON | Assuming all messages are from humans | Filter on absence of `bot_id` and absence of `subtype` (except `thread_broadcast`) |
| Slack export JSON | Assuming `profile.title` is present and meaningful | Field is optional and freeform; always handle missing/unmapped titles gracefully |
| Slack export JSON | Free plan exports only covering 90 days | Warn user if export date range appears truncated; do not assume full history is present |

---

## Performance Traps

Patterns that work at small scale but fail as usage grows.

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Single extraction call per channel | Works fine at 50 messages | Implement chunked extraction (10-20 messages/call) from the start | Degrades at ~200+ messages due to lost-in-the-middle effect |
| No deduplication of extracted rules | Rules appear once at small scale | Hash rule content + source_ts; deduplicate before conflict detection | Breaks as soon as the same policy thread is chunked across multiple extraction calls |
| Storing all extracted rules in memory | Fine at hundreds of messages | Write rules to disk after each chunk; don't accumulate in process memory | Hits memory limits at thousands of messages |
| Synchronous extraction (one call at a time) | Fast enough at small scale | Structure for async/concurrent calls even if not used in Phase 1 | Slow at 50+ channels; users wait minutes for output |

---

## Security Mistakes

Domain-specific security issues beyond general web security.

| Mistake | Risk | Prevention |
|---------|------|------------|
| Logging full message content in debug output | Slack messages may contain PII, credentials, customer data | Log message timestamps and IDs only; never log message text in production mode |
| Including PII in Claude schema definitions (enum values, property names) | PHI/PII cached in Anthropic's schema cache for 24 hours outside normal data retention | Keep schema definitions generic; put all message content in the `messages` array, never in schema fields |
| Storing raw Slack export in the output directory | Export contains full workspace history including private discussions | Operate on a copy; never write the raw export into the output directory; document this in CLI help |
| Passing user-controlled content as system prompt | Prompt injection via crafted Slack messages | Always pass Slack message content as `user` role content, never `system`; extractor instructions stay in system prompt only |

---

## "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces.

- [ ] **Extraction pipeline:** Often missing source attribution — verify each RawRule has a `source_ts` or `source_message_id` that can be traced back to a specific message
- [ ] **Conflict detection:** Often missing scope comparison — verify that two rules with non-overlapping scopes ("enterprise accounts" vs. "free tier") are NOT flagged as conflicts
- [ ] **Trust score:** Often missing operator-visible score breakdown — verify the CLI conflict report shows `recency`, `role_weight`, and `corroboration` components individually, not just the final score
- [ ] **Ingestion:** Often missing thread reply handling — verify that at least one test fixture contains a threaded reply and that reply appears as a RawMessage
- [ ] **Ingestion:** Often missing bot message filtering — verify the noise ratio is logged and bot messages are not passed to the extractor
- [ ] **Structured output calls:** Often missing `stop_reason` handling — verify every Claude API call checks `stop_reason` and handles `"refusal"` and `"max_tokens"` as distinct error cases
- [ ] **Conflict report:** Often missing the "no conflicts found" path — verify the tool produces useful output (and a meaningful exit code) when no conflicts are detected

---

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Hallucinated rules in extracted output | MEDIUM | Add `source_ts` field to schema, re-run extraction on affected chunks, manually audit flagged rules against source messages |
| Trust score systematically miscategorizing roles | LOW | Add operator override config file; assign correct weights to specific user IDs; re-run conflict detection (no re-extraction needed) |
| Bot messages included in extraction | LOW | Add filter step in ingestion, re-ingest from raw export (idempotent if ingestion is stateless) |
| Thread replies missing | MEDIUM | Re-ingest with explicit thread traversal; check if replies are in a separate file in the export |
| Keyword grouping creating phantom conflicts | MEDIUM | Add scope field to schema, re-run extraction to populate scope, re-run conflict detection with scope filtering |
| Schema too complex error from Claude API | LOW | Flatten schema; remove one level of nesting; resubmit |
| Structured output refusal (`stop_reason: "refusal"`) | LOW | Log the input chunk, skip and flag for manual review, continue pipeline; refusals are rare for business policy content |

---

## Pitfall-to-Phase Mapping

How roadmap phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Schema compliance mistaken for semantic correctness | Phase 1 | Test suite includes assertions on rule content traceability, not just parse success |
| Prompt induces rule invention from inference | Phase 1 | Test fixture with implicit-inference messages; verify they produce zero extracted rules |
| Trust score role-weight silent miscategorization | Phase 1 | Integration test with founder-titled user; verify role_weight = 1.0; CLI shows score breakdown |
| Keyword grouping: phantom conflicts and missed conflicts | Phase 1 | Fixture with scope-differentiated rules; verify non-conflicting scoped rules are not flagged |
| Thread replies invisible | Phase 1 | Test fixture with threaded reply containing the only mention of a rule |
| Bot/system messages in extraction input | Phase 1 | Test fixture with bot messages mixed in; verify zero bot-sourced rules in output |
| Recency bias auto-resolving wrong rule | Phase 1 | Show score breakdown in CLI output; keep 0.75 threshold conservative; add audit fixture |
| Lost-in-the-middle on large batches | Phase 1 | Implement chunking at 10-20 messages/call from the start |

---

## Sources

- [Anthropic Structured Outputs docs (official)](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) — schema limitations, refusal behavior, `stop_reason` handling — HIGH confidence
- [Business as Rulesual: BREX Benchmark, arXiv 2505.18542 (May 2025)](https://arxiv.org/html/2505.18542) — over-merging, lost-in-the-middle in rule extraction, logical operator confusion — MEDIUM confidence
- [Beyond JSON Mode: Structured Outputs in Production, TianPan.co (Oct 2025)](https://tianpan.co/blog/2025-10-29-structured-outputs-llm-production) — 5-20% parse failure rates, preamble contamination, type drift — MEDIUM confidence
- [LLM Structured Output Benchmarks, Cleanlab (2025)](https://cleanlab.ai/blog/structured-output-benchmark/) — inconsistent annotation, incorrect ground truth in benchmarks — MEDIUM confidence
- [Why LLMs Hallucinate More on Enterprise Documents, Adlib (2025)](https://www.adlibsoftware.com/news/why-llms-hallucinate-more-on-enterprise-documents) — structural context loss causes hallucination — MEDIUM confidence
- [Slack export official docs: How to read Slack data exports](https://slack.com/help/articles/220556107-How-to-read-Slack-data-exports) — thread_ts behavior, message subtypes, file-link-only exports — HIGH confidence
- [Slack export official docs: Export your workspace data](https://slack.com/help/articles/201658943-Export-your-workspace-data) — tier limitations, private channel access restrictions — HIGH confidence
- [Knowledge Conflicts for LLMs: A Survey, ACL Anthology (2024)](https://aclanthology.org/2024.emnlp-main.486.pdf) — systematic bias in conflict resolution, parametric knowledge override — MEDIUM confidence
- [NoLiMa benchmark, ICML 2025 (via context window research)](https://atlan.com/know/llm-context-window-limitations/) — 11/13 LLMs drop below 50% baseline at 32K tokens — MEDIUM confidence
- [How We Fixed 250 Million Job Title Classifications, RevenueBase](https://revenuebase.ai/blog/how-we-fixed-job-title-classification-at-scale) — geographic variation, keyword ambiguity in title classification — LOW confidence (single source)

---
*Pitfalls research for: LLM-powered business rule extraction CLI (Company Brain / Noledge)*
*Researched: 2026-05-16*
