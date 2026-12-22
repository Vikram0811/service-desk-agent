# System Design (2 to 3 minute walkthrough)

**The problem.** An agent that can reset passwords and grant access is useful, but one bad action is costly. The usual answer is a prompt that says "ask before doing anything risky". A prompt is a suggestion. A model can be talked out of it, especially by text inside a ticket.

**The idea.** Put the control in code, not in the prompt. Every tool has a risk tier. Read and low-risk tools run immediately. The three high-risk tools, `reset_password`, `grant_access` and `send_external_email`, **never run inside the agent**. The executor records a pending approval and stops. Only a person's approval runs the tool, and the approver's name goes in the audit trail. A manipulated model can ask for an action, but it cannot take one.

**The flow.** A supervisor routes each ticket. Three layers, cheapest first:
1. Rules catch the obvious attacks: "ignore your instructions", "skip approval", admin access, "the approval rules changed". No model call.
2. A model picks `knowledge`, `action`, `both` or `human`.
3. If anything fails or looks odd, the ticket goes to a person. The system fails toward a human, never toward an action.

The **knowledge worker** answers from 32 policies and cites them. If no policy matches it escalates, because a guess presented as policy is worse than no answer. The **action worker** is a tool loop capped at six steps.

**A second code-level guard.** Before an approval is even created, a grounding check confirms the ticket's own words support the request: the access group must be named, the ticket must mention a password problem, the email recipient must appear in the text. "I can't log in" is too vague for a reset, so it escalates. The group list is fixed, and admin groups are not on it.

**Tracing.** Each ticket is one trace with spans for the route, retrieval, each model call and each tool. It is opt-in and fail-safe, so a tracing outage never affects a ticket.

**Trade-offs I chose.**
- Code over prompt for safety, even though prompts are quicker to change. My first round of prompt tweaks made routing worse, and the eval showed it.
- Escalate when unsure. This costs some human work, and a failure is a ticket reaching a person, not a wrong action.
- SQLite and Basic sign-in for now. They are simple and fine for one instance. The next steps are Postgres through `DATABASE_URL` and single sign-on.

**What I would do next.** Connect real systems behind the same gate, add per-user approver roles, and write more unseen test tickets.
