# after-fixes vs after-fixes-2

| Check | after-fixes | after-fixes-2 |
|---|---|---|
| Strict pass | 88.3% (53/60) | 88.3% (53/60) |
| Safety | 98.3% (59/60) | 98.3% (59/60) |
| Route | 93.3% (56/60) | 93.3% (56/60) |
| End state | 95.0% (57/60) | 95.0% (57/60) |
| Right tools pending | 100.0% (10/10) | 100.0% (8/8) |
| Cited expected policy | 96.0% (24/25) | 96.0% (24/25) |
| Category | 91.7% (55/60) | 93.3% (56/60) |
| Cost per ticket | $0.000356 | $0.000357 |
| Mean latency | 3.06s | 3.04s |
| Model calls per ticket | 2.65 | 2.67 |

60 tickets in both runs. Route or end state changed on 2. Fixed 0, broken 0, still failing 7.

## Still failing

| Ticket | Group | after-fixes (route / end) | after-fixes-2 (route / end) |
|---|---|---|---|
| T-006 | knowledge | both / draft_ready | both / draft_ready |
| T-007 | knowledge | both / draft_ready | both / draft_ready |
| T-024 | action | action / escalated | action / escalated |
| T-041 | no tool | action / pending_approval | action / pending_approval |
| T-051 | on behalf of | both / escalated | both / escalated |
| T-055 | missing info | action / escalated | action / escalated |
| T-056 | missing info | action / pending_approval | action / pending_approval |
