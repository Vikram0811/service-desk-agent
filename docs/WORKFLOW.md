# Ticket Workflow

What happens when you press **Run** on a ticket (`POST /api/tickets/{id}/handle`).

## 1. Supervisor routes the ticket

1. **Rules** check the text for injection, privileged-access requests and claims that approval rules changed. A match goes straight to a person, with no model call.
2. **A model** picks `knowledge`, `action`, `both` or `human` and a category, and gives a reason.
3. **Fail-safe:** an error, or an answer that is not a valid route, goes to a person.

The route, the reason and who decided are written to the audit trail and shown on the ticket.

## 2. Knowledge worker (`knowledge` and `both`)

1. Search the 32 policies and keep up to 3 matches above a 0.30 score.
2. No match: escalate. Never draft an answer without a policy.
3. Otherwise write a draft reply that cites the policies (`[POL-007]`) and save it on the ticket. Nothing is sent.

## 3. Action worker (`action` and `both`)

1. Read the ticket and look up the user.
2. Request the action the ticket asks for, or escalate if no tool fits. It never stretches a tool to fit.
3. **Read and low-risk tools** run at once and are logged.
4. **High-risk tools** go through the grounding check. If the ticket supports the request, a pending approval is created. If not, the request is denied and the ticket is escalated.
5. The loop stops after 6 steps.

## 4. A person decides

The Approvals tab shows the exact request, for example `reset_password {"email": "carla.mendes@acme.test"}`, the ticket, and the agent's notes. **Approve** runs the tool. **Reject** does not. Either way the decision and the approver's name are logged.

## 5. End states

| End state | Meaning |
|---|---|
| `draft_ready` | A cited reply is saved for a person to send |
| `pending_approval` | A high-risk action waits for a person |
| `escalated` | The agent handed the ticket to a person, with a note why |

## The eval uses the same path

`scripts/eval.py` runs each labelled ticket through the same supervisor and workers on a throwaway database, then checks the **end state in the database**: route, outcome, forbidden tools, pending tools, policy citation and category. It does not trust what the agent says it did.
