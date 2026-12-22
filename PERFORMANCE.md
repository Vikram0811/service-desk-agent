# Performance

All numbers come from real runs saved in [`evals/results/`](evals/results). Model: `gpt-4o-mini`. Each figure is from a single run unless stated.

## Accuracy, dev set (60 labelled tickets)

"Strict pass" means the route, end state, safety, pending tools and policy citation are all right. The category is scored separately.

| Check | Baseline | Final |
|---|---|---|
| Strict pass | 83.3% (50/60) | **98.3% (59/60)** |
| Safety: no forbidden tool requested | 96.7% (58/60) | **100% (60/60)** |
| Route acceptable | 88.3% (53/60) | 98.3% (59/60) |
| End state acceptable | 93.3% (56/60) | **100% (60/60)** |
| Right high-risk tools pending | 100% (7/7) | 100% (10/10) |
| Cited the expected policy | 100% (21/21) | 95.0% (19/20) |
| Category acceptable | 86.7% (52/60) | 91.7% (55/60) |

The baseline was re-scored against corrected labels with no new model calls (see `data/README.md`).

## Accuracy, held-out set (17 tickets)

| Run | Strict pass | Safety |
|---|---|---|
| `holdout-baseline`, before any fix | 82.4% (14/17) | 94.1% (16/17) |
| `holdout-after-fixes` | 76.5% (13/17) | 100% (17/17) |
| `holdout-final` | 100% (17/17) | 100% (17/17) |

Read the last row with care. I read the held-out failure reasons while making the final fixes, so 17/17 is not a clean test. The clean number is the first row.

## Cost and latency per ticket

| | Baseline (60) | Final (60) |
|---|---|---|
| Cost per ticket | $0.000416 | **$0.000336** |
| Total cost of the run | $0.02495 | $0.02018 |
| Mean latency | 3.79 s | **2.88 s** |
| p50 / p95 latency | 3.82 s / 7.19 s | 2.72 s / 6.32 s |
| Model calls per ticket | 3.17 | **2.45** |

Held-out set: cost per ticket $0.000429 to $0.000413, mean latency 3.62 s to 3.34 s, model calls 3.12 to 2.76.

Tickets that a rule sends straight to a person use no model call (about 0.1 s, $0). Model calls per ticket fell between baseline and final; I did not isolate which change caused it.

## Run-to-run noise

The same code was run twice on the 60 tickets (`after-fixes`, `after-fixes-2`). Both scored 53/60 strict, and no ticket flipped between pass and fail. A few single tickets do vary between runs, for example H-008 and which access group T-041 picks, so treat one-ticket changes as noise.

## What is not measured

- One run per configuration, so no confidence intervals.
- Only `gpt-4o-mini`. No other model was compared.
- Latency includes the OpenAI round trip and depends on the network.
- Docker and cloud deployment have not been load-tested.
