# Results — 2026-08-05, driver 580.142, digest-pinned bake

Config: SPEC=1 (block 7), GRAPH_BS=1, INKLING_DRAFT_CTX_CAP=65536, fp4 KV, marlin, 1M ctx.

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

c=2 dips below c=1: the bs=1 graph covers only single-stream decode; the second stream forces
eager while verification contends. Recovers by c=4. If your steady state is 2–3 streams,
measure fully-eager (GRAPHS=0) — it was within noise of bs=1-graph for us everywhere else.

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
