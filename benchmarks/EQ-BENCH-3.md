# EQ / roleplay — EQ-Bench 3

First published EQ-Bench 3 measurement of Inkling-Small. Run 2026-08-07 against the serving stack in this repo (NVFP4, fp4 KV, DSpark speculation, TP=2 across two DGX Sparks).

## Result

| | |
|---|---|
| Leaderboard Elo (normalised) | **1494.18** |
| Elo raw | 1287.06 |
| Rubric score (0–100) | 73.25 |
| Judge (rubric + Elo) | `anthropic/claude-opus-4.6` (via OpenRouter) |
| Protocol | [EQ-Bench 3](https://github.com/EQ-bench/eqbench3): 45 multi-turn EQ/roleplay scenarios |
| Generation | entirely on the two-Spark pair |

## Context

The neighborhood on the ladder (~25 of 88 models at time of writing):

```
 1488   gpt-5-chat
 1491   deepseek-v4-flash (0423)
  →     1494   Inkling-Small (this run, 276B-A12B)
 1500   o3
 1511   claude-sonnet-4.5
```

One 95% confidence interval covers this whole cluster — read it as a tie with o3 / gpt-5-chat / deepseek-v4-flash, not as a rank.

For calibration we also ran `deepseek-v4-flash-0731` through the identical protocol and judge (2026-08-10, model served via API): normalised Elo **1564.9**, rubric 76.35, zero API failures. The newer flash checkpoint clears this cluster decisively on this bench.

**Comparability caveat.** As with the creative-writing bench, Elo is solved against the ladder snapshot shipped in the bench repo, and the judge model id is part of the protocol — a different judge produces a different ladder. Placement is a neighborhood, not an exact site rank.

## Reproduction

```bash
git clone https://github.com/EQ-bench/eqbench3 && cd eqbench3
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# .env: TEST_API_URL/TEST_API_KEY → this repo's endpoint, judge key for OpenRouter,
#       REQUEST_TIMEOUT=3600 (prose streams at ~22 tok/s run long)
.venv/bin/python3 eqbench3.py \
  --test-model inkling-small \
  --judge-model anthropic/claude-opus-4.6 \
  --run-id run-1 --threads 4
```

The harness traps documented in [CREATIVE-WRITING.md](CREATIVE-WRITING.md) apply here too: low default timeouts discard slow-but-good generations, the judge id passes through verbatim (OpenRouter needs the vendor prefix), and a run that never matched an opponent still prints the default Elo. A suspiciously round Elo from this family of harnesses is a failure signature, not a score.
