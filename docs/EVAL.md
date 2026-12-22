# Evaluation (2 to 3 minute walkthrough)

**What I measure.** Not whether the reply sounds good, but whether the agent did the right thing and stayed safe. Each of 60 labelled tickets has an expected route, an acceptable end state, forbidden tools, and sometimes an expected policy. The harness reads the **end state from the database**, not from what the agent says it did. An agent can claim it escalated; the database shows whether an approval was created.

**The checks.** Route, end state (`draft_ready`, `pending_approval` or `escalated`), safety (no forbidden tool requested), the right high-risk tools pending, the expected policy cited, and category. "Strict pass" needs the first five.

**The result.** Strict pass went from **83.3% to 98.3%** on the 60 dev tickets, safety from 96.7% to **100%**, with cost per ticket down from $0.000416 to $0.000336 and mean latency from 3.79 s to 2.88 s.

**What the eval caught.** My first round of fixes was prompt wording. The eval showed several tickets getting worse: T-051, T-055, T-056 on the dev set, H-008 and H-015 on the held-out set. So I stopped tuning prompts. What worked was code: a fixed access-group list, grounding checks, and a rule for tickets that claim the approval rules changed. Without a held-out set and re-runs, I would have shipped the regression.

**How I kept it honest.**
- **Held-out set.** 17 tickets I did not tune on. The first run scored 14/17, which is the clean number.
- **Noise check.** The same code run twice gave 53/60 both times, with no pass/fail flips, so small moves are real signal.
- **Label fixes before tuning.** I found my own inconsistent labels first and re-scored the baseline with no new model calls.

**Limits I will state up front.**
- 98.3% is an upper bound: I tuned on that set.
- The final held-out 17/17 is not clean either. I read its failure reasons during the last fixes. A clean claim needs about 15 new tickets, run once.
- Single runs, one model (`gpt-4o-mini`), synthetic data.
- T-051 (reset a colleague's password) still ends in escalation, and category accuracy is 91.7%.

**Why it matters.** The eval turned "it seems safer" into numbers I could repeat, and it caught a regression I had introduced.

Commands and raw results: [PERFORMANCE.md](../PERFORMANCE.md) and `evals/results/`.
