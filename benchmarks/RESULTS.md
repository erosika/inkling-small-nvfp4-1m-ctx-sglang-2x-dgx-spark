# Results — 2026-08-05, driver 580.142, digest-pinned bake

Config: SPEC=1 (block 7), GRAPH_BS=1, INKLING_DRAFT_CTX_CAP=65536, fp4 KV, marlin, 1M ctx.

## Quality benchmarks (all generation on this stack)

| bench | result | judge | date | detail |
|---|---|---|---|---|
| EQ-Bench creative writing v3 | Elo 1545.2 · rubric 72.3 | sonnet-4.6 | 08-06 | [CREATIVE-WRITING.md](CREATIVE-WRITING.md) |
| EQ-Bench 3 | Elo 1494.2 · rubric 73.25 | opus-4.6 | 08-07 | [EQ-BENCH-3.md](EQ-BENCH-3.md) |
| RPBench-Auto | char 0.468 · scene 0.725 vs gpt-4o | gpt-4-turbo | 08-07 | [RPBENCH.md](RPBENCH.md) |

Everything below is throughput and serving behavior.

## Upstream accept_probe.py (n=32, temp 0, continuation seeds)

```
accept mean 3.89 ± 0.16 (se)   range 1.88–5.33
tok/s  mean 35.6 ± 1.4 (se)    range 20.0–48.0
```

Point the probe at localhost first: `sed 's|10.100.10.1|127.0.0.1|' accept_probe.py`.

## Concurrency sweep (bench_concurrency.py, 128 tok, temp 0)

| streams | aggregate tok/s | per-stream |
|---|---|---|
| 1 | 34.6 | 34.6 |
| 2 | 30.3 | 15.2 |
| 4 | 48.5 | 12.1 |
| 8 | 76.1 | 9.5 |
| 16 | 90.3 | 5.6 |

The c=2 dip above is boot-dependent, not structural: a later boot of the identical config
measured c=2 at 54.1 aggregate (healthy) and c=16 at 109.4. Concurrency behavior varies
boot-to-boot with JIT compilation; treat single-boot sweep shapes as indicative only.

## Temperature sensitivity (c=1, n=4 per point)

| temp | tok/s |
|---|---|
| 0.0 | 30.2 |
| 0.6 | 23.9 |
| 1.0 | 18.4 |

Draft acceptance degrades under sampling — the model accepts best against its own greedy path.

## Workload split (3-run curls, indicative only)

structured lists/JSON ≈ 48–51 tok/s · chat-templated prose ≈ 22 tok/s. The accept rate is
the throughput; keep agent output structured and cool.

## Reproduction pass — fresh boot, identical config (2026-08-06)

| metric | first boot | reproduction |
|---|---|---|
| probe tok/s (n=32) | 35.6 ± 1.4 | 34.3 ± 1.6 |
| probe accept | 3.89 ± 0.16 | 3.40 ± 0.17 |
| aggregate @16 | 90.3 | 109.4 |
| temp 0 / 0.6 / 1.0 | 30.2 / 23.9 / 18.4 | 34.1 / 24.7 / 16.0 |
| structured / prose curls | ~48–51 / ~22 | 51.1 / 22.9 |

Headline throughput reproduces within standard error across boots; accept and concurrency
shape carry boot-to-boot variance from JIT compilation. Quote the probe means, not the
single-boot extremes.
