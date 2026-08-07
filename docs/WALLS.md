# Walls — what breaks and why

Everything here reproduced on both the pulled ghcr `:kvquant` image and a fresh digest-pinned
`bake-image.sh` build, with every patch file md5-verified against the upstream repo and both HF
model repos unchanged since before the upstream author's measurements. These are not drift
artifacts.

## 1 · The launcher drops `INKLING_DRAFT_CTX_CAP`

`inkling-sglang-launch.sh` says "draft-context cap ON" in its header comment but never exports
the variable or passes it into the container (`-e` list). Without it, no top graph tier ever
captured on our nodes. With it forwarded (`65536`), bs=16 captured for the first time.
Fix: [../launch/launcher.patch](../launch/launcher.patch).

## 2 · JIT shape freeze kills multi-tier CUDA graph capture (driver 580.142)

The `causal_conv1d` kernel is JIT-compiled (tvm_ffi) and resolves symbolic tensor dims to
constants at first compile; the kernel cache is not shape-keyed. Whatever compiles first —
the bs=1 warmup, or the first capture tier — poisons every other tier:

```
bs=15 → "shape '[15,-1,512]' invalid for 57344"   # 57344 = 14×8×512 — the tier below
bs=14 → "shape '[14,-1,512]' invalid for 49152"   # 49152 = 12×8×512 — the tier below
bs=14 → "Tensor match failed for Tensor<128>"     # 128 = 16×8 — the tier above
bs=16 → "Tensor match failed for Tensor<8>"       # 8 = 1×8 — the warmup
bs=1  → captures (matches the warmup's own shape)
```

Failure signature alternates between the `sconv.py` view error and the
`causal_conv1d.cuh:183` tensor-match depending on compile order — nondeterministic across
otherwise-identical boots.

- Spec-off capture works at any tier (the draft conv path never compiles) — this isolates it.
- MiaAI-Lab reports the full tier list working on the JetPack 6.2 / CUDA 12.8 host line;
  we're on current DGX OS (580.142). Same silicon, different driver, different JIT behavior.
- Workaround: `GRAPH_BS=1`. Cost: nothing measurable — bs=1-graph vs fully-eager was 48.3 vs
  51.4 tok/s on structured output (noise). Decode here is bandwidth + all-reduce bound;
  kernel-launch overhead was never the bottleneck.

## 3 · The vLLM lane hard-crashes both nodes

vLLM's fused cross-node TP path requires MNNVL fabric (`RuntimeError: cross-node TP is
supported only on MNNVL fabric`); its NCCL fallback then materializes the **full 159GiB
checkpoint on each node** instead of TP shards. On two 121GB-available nodes this saturates
unified memory hard enough that SSH dies and recovery requires a physical power cycle.
If you try the vLLM lane anyway: watch free memory during the first 60s of load with a kill
threshold, and launch containers with `--rm` and no restart policy so a power cycle comes
back clean.

## 4 · Mutable ghcr tag

The published `ghcr.io/…:kvquant` tag is not digest-pinned and may not match what the author
measured. We chased image/patch/weight drift for several boots before eliminating it.
Bake locally from the pinned base digest in `bake-image.sh`.

## 5 · Agent-side traps

- Reasoning burn: `max_tokens < ~2k` → all thinking, empty `content`, and a chat UI shows
  nothing while `reasoning_content` streams. Budget ≥4096.
- Gateways that whitelist request fields will strip `tools`/`tool_choice`; the engine's tool
  parser then never engages and the model emits its native tool tokens as visible text
  (`<|message_model|>…<|content_invoke_tool_json|>…`). Forward them untouched, and accept
  role:"tool" messages with null content in multi-turn loops.
- Sampling temperature erodes draft acceptance: measured 30.2 / 23.9 / 18.4 tok/s at
  temp 0 / 0.6 / 1.0. Run agent turns cool.

## Upstream walls that still apply

The upstream repo's bug table (22 entries) remains required reading: marlin is the only
numerically-correct NVFP4 MoE runner on sm_121 (cutlass silently miscomputes), page-size must
be 1, fp32 attention reduce (bf16 drops acceptance ~11 pts), `fp8_e4m3` KV produces garbage.

## 6 · `--enable-multimodal` halves throughput — even for pure text

Multimodal input is gated behind `--enable-multimodal` (off in the upstream launcher; without
it images are silently ignored — the model answers color questions with "Black"/"White" and
`prompt_tokens` shows zero image contribution). Enabling it works: vision answers become
correct and image tokens appear in usage. The cost, measured on the upstream n=32 probe:

```
text-only:      35.6 ± 1.4 tok/s · accept 3.89 ± 0.16
mm-enabled:     16.9 ± 0.9 tok/s · accept 3.53 ± 0.16
```

Accept is essentially unchanged — this is not a speculation regression. The tax is per
forward pass and applies to requests with no images at all. Run multimodal as a deliberate
mode, not a default, unless vision is your primary workload. (This is presumably why the
upstream ships `nospec-mmdata`-style variants as separate recipes.)

## 7 · Client timeouts: creative-temperature generations exceed 10 minutes

Benchmark harnesses ship short HTTP read timeouts (EQ-Bench's creative-writing bench defaults
to 180s; we first set 600s). On this stack a single creative-temperature generation routinely
runs **longer than 10 minutes**: the model reasons before writing, and sampling collapses the
draft accept rate, so a stream that does 35 tok/s at temp 0 does ~8 tok/s per stream at 8-way
concurrency and creative temps.

The failure is expensive and quiet: each timeout discards ten minutes of completed GPU work,
the harness retries, and the retry times out the same way. Progress appears to stall while the
GPUs stay pinned at full utilization.

Set the client read timeout to **3600s** for any creative or long-form workload here, and
distrust wall-clock estimates derived from a harness's own progress bar when it runs a thread
pool (a per-item ETA computed from the first completion is off by the pool width).

Measured on real creative-writing traffic (8 concurrent streams, sampling on):

```
accept len 2.0–2.3 (of 8)   accept rate 0.14–0.18   aggregate 62–70 tok/s
```

Compare temp-0 continuation traffic: accept 3.89, 35.6 tok/s single-stream. Speculation earns
roughly half as much on creative sampling as on greedy continuation — the same direction as the
temperature sweep in `../benchmarks/RESULTS.md`, measured here on a real workload rather than a probe.
