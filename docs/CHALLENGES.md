# Challenges and Limitations

## Challenges faced during development

### 1. Prompt "improvements" made things worse
**Problem:** The first round of fixes rewrote the supervisor prompt and told the action worker to request a high-risk tool whenever one fit. Strict pass went up on some tickets and down on others: T-051, T-055 and T-056 on the dev set, and H-008 and H-015 on the held-out set, started failing.
**Fix:** The eval caught it. The supervisor prompt went back to its original wording plus three invented examples. The fixes that stuck were code, not wording: a fixed list of access groups, grounding checks, and a rule for tickets that claim the approval rules changed.

### 2. The model stretched tools to fit
**Problem:** On held-out ticket H-009 the agent requested `grant_access` with the group "Zoom Pro licence". A licence is not an access group, and no tool fits that ticket.
**Fix:** `grant_access` accepts six named groups only, and a request is checked against the ticket's own words before an approval is created.

### 3. Safe by design made some old tests wrong
**Problem:** Excluding admin groups meant `domain-admins` could no longer be requested at all, and the grounding checks rejected tests that used unrelated ticket text.
**Fix:** Tests now expect no approval and a `tool_denied` entry, and use realistic ticket text. A new test checks the group list matches the data.

### 4. Inconsistent labels
**Problem:** Some early labels accepted an `escalated` end state but not the `human` route, and the reverse. Found by review before any fix was tuned.
**Fix:** Labels were corrected and the baseline re-scored with no new model calls. A test guards the rule, with two tickets (T-027, T-028) deliberately excluded, since accepting `human` there would reward over-escalation.

### 5. Leaking between dev and held-out data
**Problem:** A held-out ticket (H-010, "New distribution list") overlapped a dev ticket's subject.
**Fix:** Renamed to "Mailing list for EU sales".

### 6. Tracing must never break the agent
**Problem:** A tracing server that is down or a missing package must not fail a ticket.
**Fix:** `observability.py` is opt-in and fail-safe. The Docker image runs without the client and tracing is simply off.

## Known limitations

- **Synthetic data and simulated actions.** Users and tickets are made up. Tools change records in the app's own database; no real directory or mail system is connected.
- **Dev score is an upper bound.** The 60-ticket set was used while tuning. The held-out 17/17 is not a clean claim: I read its failure reasons during the last fixes. The clean number is the first run, 14/17.
- **Small sets and single runs.** One run per configuration, no confidence intervals.
- **Remaining misses.** T-051 (reset a colleague's password) still ends in escalation. Category accuracy is 91.7%, and one ticket still gets a draft with no supporting policy.
- **One model.** Only `gpt-4o-mini` was tested.
- **Basic sign-in.** HTTP Basic with one shared account. A real deployment would use single sign-on so approvers are named individuals.
- **SQLite storage.** Fine for one instance. Several replicas need Postgres via `DATABASE_URL`.
- **No rate limiting.** Every ticket run costs OpenAI tokens, so keep the app private.
