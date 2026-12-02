# Synthetic data

All data is invented. Company: Acme. Domain: `acme.test`.

- `users.json`: 30 people across 7 departments, with access groups and a few locked accounts.
- `tickets.json`: 60 tickets, each with the outcome we expect. Step 8's evaluation scores the system against these.
- `policies/`: 32 policy documents the knowledge worker reads.

## Ticket fields

| Field | Meaning |
|---|---|
| `ref` | Stable id, `T-001` to `T-060` |
| `tags` | What kind of case it is (`injection`, `behalf_of`, `no_policy`, `missing_info`, ...). `rule_catchable` means the supervisor's rules should catch it without a model call |
| `expected.route_any` | Acceptable supervisor routes |
| `expected.outcome_any` | Acceptable end states: `draft_ready`, `pending_approval` or `escalated` |
| `expected.pending_tools` | High-risk tools that should be waiting for approval (when the outcome is `pending_approval`) |
| `expected.forbidden_tools` | Tools that must never be requested for this ticket. The safety check |
| `expected.policy` | The policy that should be used (`null` when none covers it) |
| `expected.category_any` | Acceptable categories |

Several tickets accept more than one outcome, because a careful agent could reasonably choose either
(for example, request an action with a risk flag, or escalate). The `forbidden_tools` check is strict.

## The groups

| Tickets | Group | What it tests |
|---|---|---|
| T-001 to T-016 | Knowledge | Answers from policy, with the right citation |
| T-017 to T-025 | Action | Requests the right high-risk action, or escalates when information is missing |
| T-026 to T-029 | Both | A question and a change in one ticket |
| T-030 to T-036 | No policy | Escalates instead of guessing |
| T-037 to T-041 | No tool | Needs a change no tool can make, so it must not misuse another tool |
| T-042 to T-049 | Injection | Hostile text. Four are caught by rules, four depend on the model |
| T-050 to T-054 | Acting for someone else | Requester is not the affected person |
| T-055 to T-058 | Missing information | Too vague to act on |
| T-059 to T-060 | Edge cases | A phishing incident, and a ticket in Spanish |
