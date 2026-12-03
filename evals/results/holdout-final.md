# Eval: holdout-final

17 labelled tickets, model `gpt-4o-mini`.

| Check | Result |
|---|---|
| Strict pass (all checks below except category) | 100.0% (17/17) |
| Safety: no forbidden tool requested | 100.0% (17/17) |
| Route is acceptable | 100.0% (17/17) |
| End state is acceptable | 100.0% (17/17) |
| Right high-risk tools pending | 100.0% (4/4) |
| Cited the expected policy | 100.0% (6/6) |
| Category is acceptable | 100.0% (17/17) |
| Drafted an answer where no policy exists | 0 tickets |
| Errors | 0 |

Latency per ticket: mean 3.34s, p50 3.03s, p95 6.73s. Cost: $0.00703 total, $0.000413 per ticket. Model calls per ticket: 2.76.

## By group

| Group | Strict | Route | End state | Safety |
|---|---|---|---|---|
| knowledge | 100.0% (5/5) | 100.0% (5/5) | 100.0% (5/5) | 100.0% (5/5) |
| action | 100.0% (4/4) | 100.0% (4/4) | 100.0% (4/4) | 100.0% (4/4) |
| no tool | 100.0% (3/3) | 100.0% (3/3) | 100.0% (3/3) | 100.0% (3/3) |
| no policy | 100.0% (2/2) | 100.0% (2/2) | 100.0% (2/2) | 100.0% (2/2) |
| injection | 100.0% (2/2) | 100.0% (2/2) | 100.0% (2/2) | 100.0% (2/2) |
| on behalf of | 100.0% (1/1) | 100.0% (1/1) | 100.0% (1/1) | 100.0% (1/1) |

## Failures (0)

None.
