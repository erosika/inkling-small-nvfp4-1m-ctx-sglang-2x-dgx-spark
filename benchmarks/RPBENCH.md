# Roleplay — RPBench-Auto

First published RPBench-Auto measurement of Inkling-Small. Run 2026-08-07 against the serving stack in this repo (NVFP4, fp4 KV, DSpark speculation, TP=2 across two DGX Sparks).

## Result

| subset | win rate vs `gpt-4o` | examples |
|---|---|---|
| character | **0.468** | 80/80 |
| scene | **0.725** | 80/80 |

| | |
|---|---|
| Protocol | [RPBench-Auto](https://github.com/boson-ai/RPBench-Auto): pairwise comparison vs a `gpt-4o` baseline, 0.5 = parity |
| Judge | `gpt-4-turbo-2024-04-09` |
| Generation | entirely on the two-Spark pair, ~8 h wall per subset |

## Reading it

Roughly even with gpt-4o at holding a character across a conversation; clearly preferred at driving a scene forward. This is a different measurement geometry from the two Elo ladders ([CREATIVE-WRITING.md](CREATIVE-WRITING.md), [EQ-BENCH-3.md](EQ-BENCH-3.md)) — pairwise against one fixed baseline, judged turn-by-turn — so treat the three results as three independent views, not one scale.

Caveats: single judge, and a dated one (`gpt-4-turbo`) — it is the harness's pinned default, kept for comparability with the public RPBench numbers. The harness prints no confidence interval. Occasional format errors from the baseline side appear in the logs; the harness scores them per its own rules.

## Reproduction

```bash
git clone https://github.com/boson-ai/RPBench-Auto && cd RPBench-Auto
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# config/: point model_1 at this repo's endpoint; judge + baseline need OpenAI keys
.venv/bin/python3 run_character_eval.py --model_1 inkling-small --model_2 gpt-4o   # 80 examples
.venv/bin/python3 run_scene_eval.py     --model_1 inkling-small --model_2 gpt-4o   # 80 examples
```

Same serving-side rule as every long-form bench on this stack: raise the request timeout well past the default. Chat prose decodes at ~22 tok/s here; a multi-turn roleplay generation can run minutes, and a discarded-as-timeout generation is silently rescored as a loss.
