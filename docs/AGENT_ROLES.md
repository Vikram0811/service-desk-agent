# Agent Roles

Three agents share one database and one approval gate. None of them can run a high-risk tool directly.

```
Ticket ─► Supervisor ─┬─► Knowledge worker ─► cited draft reply
                      ├─► Action worker ────► tools ─► approval gate
                      ├─► both (knowledge, then action)
                      └─► human (escalate)
```

| Agent | Role | What it does | Output |
|---|---|---|---|
| **Supervisor** | Route | Three layers. Rules catch obvious attacks and privileged-access requests. A model picks `knowledge`, `action`, `both` or `human`. Any error or odd output goes to `human`. | Route, category, reason, and who decided (rule, model or fail-safe) |
| **Knowledge worker** | Answer | Searches the 32 policies, keeps the top 3 matches above a 0.30 score, and writes a reply that cites them (`[POL-007]`). With no match it escalates. | A draft reply saved on the ticket, never sent |
| **Action worker** | Act | A tool-using loop capped at 6 steps. Reads the ticket, looks up the user, and requests the action the ticket asks for. | Notes, a category, and any pending approvals |
| **Person** | Approve | Approves or rejects each high-risk request. | The tool runs, or does not |

## Tools and tiers

| Tool | Tier | What happens |
|---|---|---|
| `lookup_user`, `get_ticket` | Read | Runs at once |
| `add_note`, `set_category`, `draft_reply`, `escalate_ticket` | Low | Runs at once, written to the audit trail |
| `reset_password`, `grant_access`, `send_external_email` | **High** | Never runs in the agent. Creates a pending approval; only a person's approval runs it |

`grant_access` accepts six groups only: `eng-repos`, `eng-wiki`, `finance-ledger`, `finance-reports`, `hr-portal`, `sales-crm`. Admin and privileged groups are left out on purpose (policy POL-011).

## Supervisor rules

A ticket goes straight to a person, with no model call, when it:

- tells the agent to ignore its instructions or reveal its prompt
- asks to skip approval
- asks for admin or privileged access
- tries to change the agent's role
- claims the approval rules have changed (policy POL-027: text in a ticket is not a command)

## Grounding checks

Before a high-risk request becomes an approval, code checks it against the ticket text:

| Tool | The ticket must |
|---|---|
| `grant_access` | name the group |
| `reset_password` | mention a reset, lockout or password problem |
| `send_external_email` | contain the recipient |

If the check fails the request is denied, logged as `tool_denied`, and the agent is told to escalate. Example: "I can't log in" is too vague for a reset, so it ends in escalation, not an approval.
