# Creative writing — EQ-Bench v3

First published creative-writing measurement of Inkling-Small. Run 2026-08-06 against the serving stack in this repo (NVFP4, fp4 KV, DSpark speculation, TP=2 across two DGX Sparks).

## Result

| | |
|---|---|
| Leaderboard Elo (normalised) | **1545.2** |
| Elo raw | 1381.75 |
| Rubric score (0–100) | 72.30 |
| Judge | `anthropic/claude-sonnet-4.6` (via OpenRouter) |
| Protocol | [EQ-Bench creative-writing v3](https://github.com/EQ-bench/creative-writing-bench): 32 prompts × 3 iterations = 96 pieces |
| Generation | entirely on the two-Spark pair, ~2 h wall |

## Context

Slotted into the public leaderboard (eqbench.com, 116 models at time of writing):

```
 30.  1614   thinkingmachines/Inkling (975B)
 34.  1577   kimi-k2.5
 35.  1573   claude-opus-4
 36.  1569   deepseek-v4-pro
 37.  1554   deepseek-v4-flash
  →   1545   Inkling-Small (this run, 276B-A12B)
 39.  1491   gemini-3-pro-preview
 40.  1489   deepseek-v3.2
```

Inkling-Small scores ~96% of its 975B sibling's creative Elo at under a third of the parameters. Neither Inkling had a small-model number before this run.

**Comparability caveat.** This Elo was solved against the ladder snapshot shipped in the bench repo (2026-06-19, 107 models); the live site ladder has since grown to 116. Shared anchor models agree well across the two ladders (deepseek-v4-flash: 1555 local vs 1554 site; kimi-k2.5 and gemini-3-pro drift ~15–30 points), so read the placement as "≈60–100 Elo below big Inkling, beside deepseek-v4-flash", not as an exact site rank. The site's rubric column is on a 0–20 scale and is not directly comparable to the 0–100 rubric printed by the harness.

## Reproduction

```bash
git clone https://github.com/EQ-bench/creative-writing-bench && cd creative-writing-bench
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt trueskill
unzip creative_bench_runs.zip   # ladder runs — the harness does NOT unzip these
unzip elo_results.zip           # without them the Elo stage silently returns the 1200 default
# .env: TEST_API_URL → this repo's endpoint, judge key for OpenRouter
.venv/bin/python3 creative_writing_bench.py \
  --test-model inkling-small \
  --judge-model anthropic/claude-sonnet-4.6 \
  --runs-file creative_bench_runs.json \
  --creative-prompts-file data/creative_writing_prompts_v3.json \
  --run-id run-1 --threads 8 --iterations 3
```

Three harness traps, each of which prints a plausible score instead of failing:

1. `REQUEST_TIMEOUT` defaults low; creative generations on a ~22 tok/s prose stream run past 10 minutes. Set `REQUEST_TIMEOUT=3600` or completed generations are discarded as timeouts and silently retried.
2. The judge model id passes through verbatim to the judge API. OpenRouter needs the vendor prefix (`anthropic/claude-sonnet-4.6`); the unprefixed Anthropic-API name 400s on every call — and the run still reports "completed" with the default Elo of 1200.
3. The opponent ladder ships zipped (`creative_bench_runs.zip`, `elo_results.zip`) and the harness never extracts it. Without unzipping, the Elo stage finds no opponents, skips every matchup, and again prints 1200.

An Elo of exactly 1200.0 from this harness is a failure signature, not a score.
