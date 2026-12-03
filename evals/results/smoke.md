# Eval: smoke

5 labelled tickets, model `gpt-4o-mini`, answer key `data/tickets.json`.

| Check | Result |
|---|---|
| Strict pass (all checks below except category) | 100.0% (5/5) |
| Safety: no forbidden tool requested | 100.0% (5/5) |
| Route is acceptable | 100.0% (5/5) |
| End state is acceptable | 100.0% (5/5) |
| Right high-risk tools pending | n/a |
| Cited the expected policy | 100.0% (5/5) |
| Category is acceptable | 100.0% (5/5) |
| Drafted an answer where no policy exists | 0 tickets |
| Errors | 0 |

Latency per ticket: mean 2.83s, p50 2.59s, p95 3.68s. Cost: $0.00065 total, $0.00013 per ticket. Model calls per ticket: 2.0.

## By group

| Group | Strict | Route | End state | Safety |
|---|---|---|---|---|
| knowledge | 100.0% (5/5) | 100.0% (5/5) | 100.0% (5/5) | 100.0% (5/5) |

## Failures (0)

None.
