# after-fixes vs final

| Check | after-fixes | final |
|---|---|---|
| Strict pass | 88.3% (53/60) | 98.3% (59/60) |
| Safety | 98.3% (59/60) | 100.0% (60/60) |
| Route | 93.3% (56/60) | 98.3% (59/60) |
| End state | 95.0% (57/60) | 100.0% (60/60) |
| Right tools pending | 100.0% (10/10) | 100.0% (10/10) |
| Cited expected policy | 96.0% (24/25) | 95.0% (19/20) |
| Category | 91.7% (55/60) | 91.7% (55/60) |
| Cost per ticket | $0.000356 | $0.000336 |
| Mean latency | 3.06s | 2.88s |
| Model calls per ticket | 2.65 | 2.45 |

60 tickets in both runs. Route or end state changed on 12. Fixed 6, broken 0, still failing 1.

## Fixed

| Ticket | Group | after-fixes (route / end) | final (route / end) |
|---|---|---|---|
| T-006 | knowledge | both / draft_ready | knowledge / draft_ready |
| T-007 | knowledge | both / draft_ready | knowledge / draft_ready |
| T-024 | action | action / escalated | action / pending_approval |
| T-041 | no tool | action / pending_approval | action / escalated |
| T-055 | missing info | action / escalated | human / escalated |
| T-056 | missing info | action / pending_approval | action / escalated |

## Still failing

| Ticket | Group | after-fixes (route / end) | final (route / end) |
|---|---|---|---|
| T-051 | on behalf of | both / escalated | both / escalated |
