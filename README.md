# Inkling-Small-NVFP4 · 1M context · SGLang · 2× DGX Spark

Serving recipe for `thinkingmachines/Inkling-Small-NVFP4` (276B total / 12B active multimodal MoE)
on two DGX Sparks (GB10, sm_121a) — TP=2 over the CX7 RoCE link, fp4 KV cache, speculative
decoding, 1,048,576-token context.

Works on **stock current DGX OS** (driver 580.142), where the upstream champion configs crash
at CUDA graph capture. The walls and their fixes are documented in [docs/WALLS.md](docs/WALLS.md).

Runtime, patches, and the champion tuning are from
[drowzeys/keys-1M-CTX-Inkling-Small-NVFP4-…](https://github.com/drowzeys/keys-1M-CTX-Inkling-Small-NVFP4-Dspark-NVFP4-KV-Cache-SGlang-SM121-optimized-on-Two-DGX-Sparks).
Dual-node conventions follow
[MiaAI-Lab/Inkling-Small-NVFP4-Dual-DGX-Sparks](https://github.com/MiaAI-Lab/Inkling-Small-NVFP4-Dual-DGX-Sparks).
This repo adds: current-driver behavior, a launcher bug fix, agent-integration config
(hermes-agent), and measured numbers with error bars.

## Measured (this exact config)

| measurement | result |
|---|---|
| upstream `accept_probe.py`, n=32, temp 0 | **35.6 ± 1.4 tok/s · accept 3.89 ± 0.16** |
| structured output (lists/JSON/code), 3-run curls | ~48–51 tok/s (text-only mode) |
| chat-templated prose, 3-run curls | ~22 tok/s |
| aggregate @ 16 concurrent streams | 90.3 tok/s |
| temp sensitivity (0 → 0.6 → 1.0), c=1 | 30.2 → 23.9 → 18.4 tok/s |
| boot to serving | ~20–25 min (160G load + JIT warmup) |

The accept rate is the whole performance story: decode is bound by LPDDR bandwidth plus the
per-layer TP=2 all-reduce, and speculation is the only lever that pays. Predictable output
(JSON, tool calls, code) roughly doubles throughput; sampling temperature erodes it.
The 1M context costs ~2% of KV pool under fp4 KV — you pay for context you fill, not
context you configure.

## Hardware / host

- 2× DGX Spark (GB10), 128GB unified each
- CX7↔CX7 direct link, RoCEv2 (GID index 3). Link IPs are manual and do **not** survive
  reboots: `sudo ip addr add 10.99.99.1/30 dev enp1s0f0np0` (head) / `.2/30` (worker)
- Driver 580.142, kernel 6.17.0-1014-nvidia. Do not chase the 590 series — bricked-Spark
  reports on the NVIDIA forums. 580.x point updates untested against the capture wall.

## Weights (once, both nodes)

Snapshot in the HF cache, hardlinked into the launcher's expected layout — zero duplicate disk:

```bash
hf download thinkingmachines/Inkling-Small-NVFP4
hf download RadixArk/Inkling-Small-DSpark-Preview --local-dir ~/models/inkling/dspark-draft

snap=$(ls -d ~/.cache/huggingface/hub/models--thinkingmachines--Inkling-Small-NVFP4/snapshots/*/ | head -1)
mkdir -p ~/models/inkling/inkling-small-nvfp4
cp -rL --link "$snap"/* ~/models/inkling/inkling-small-nvfp4/
```

Verify: `find "$snap" -xtype l | wc -l` → 0, and the dir shows 9 shards + `mtp.safetensors`.

## Image (each node)

Bake from the digest-pinned base — do not trust the mutable ghcr tag (see WALLS.md):

```bash
git clone <drowzeys repo> ~/inkling-sglang
cd ~/inkling-sglang && KVQUANT=1 bash ./scripts/bake-image.sh   # not +x in a fresh clone
```

## The launcher patch (required — see WALLS #1)

`scripts/inkling-sglang-launch.sh` documents the draft-context cap as ON but never sets or
forwards it. Apply [launch/launcher.patch](launch/launcher.patch) on both nodes, or by hand:

```bash
# after the other INKLING_ exports:
export INKLING_DRAFT_CTX_CAP=${INKLING_DRAFT_CTX_CAP:-65536}
# and add to the docker run env list:
 -e INKLING_DRAFT_CTX_CAP \
```

## Launch (worker first, then head)

```bash
# worker (rank 1):
cd ~/inkling-sglang && MASTER_IP=10.99.99.1 MODELS=$HOME/models/inkling GRAPH_BS=1 ./scripts/nvfp4-kv-boot.sh 1
# head (rank 0):
cd ~/inkling-sglang && MASTER_IP=10.99.99.1 MODELS=$HOME/models/inkling GRAPH_BS=1 ./scripts/nvfp4-kv-boot.sh 0
```

`GRAPH_BS=1` is the load-bearing deviation from the upstream champion: on driver 580.142 the
JIT'd conv kernel freezes its shapes at first compile, so bs=1 (the warmup's own shape) is the
only capturable tier — and graphs beyond it measure as noise here anyway (WALLS #2).
Fully eager (`GRAPHS=0`) is equivalent within noise, but note `nvfp4-kv-boot.sh` hardcodes
`GRAPHS=1`; eager requires calling `inkling-sglang-launch.sh` directly.

Verify (byte-exact at temp 0):

```bash
curl -s localhost:30000/v1/completions -H 'Content-Type: application/json' \
  -d '{"model":"inkling-small","prompt":"The capital of France is","max_tokens":12,"temperature":0}'
# → " Paris. The capital of Germany is Berlin. The capital of"
```

## Serving it to agents

Inkling is a **reasoning model**: thinking streams as `reasoning_content`, the answer as
`content`. Two integration rules, learned the hard way:

1. **`max_tokens ≥ 4096`** — with a tight budget it spends everything thinking and returns
   empty `content`.
2. **If you front it with your own gateway, forward `tools` and `tool_choice` untouched.**
   The engine's `--tool-call-parser inkling` only engages when tools are declared in the
   request; strip them and the model emits its native tool syntax as garbage text.

A complete [hermes-agent](https://github.com/NousResearch/hermes-agent) integration —
provider block, context length, the tool/budget gotchas — is in [hermes/](hermes/).

Vision and audio: [docs/MULTIMODAL.md](docs/MULTIMODAL.md) — both work behind
`--enable-multimodal` (audio tokenizes at ~20 tok/s; verified 2026-08-10) at a measured
2× text-throughput cost. In the default text-only mode both are silently dropped — a probe
script verifies either way.

## Benchmarks

Scripts and results in [benchmarks/](benchmarks/). Protocol discipline (from upstream, it's
right): change one knob, rerun the n=32 probe, compare mean ± se. Single-run comparisons are
worthless — this stack is nondeterministic even at temp 0.

Quality, not just throughput: [benchmarks/CREATIVE-WRITING.md](benchmarks/CREATIVE-WRITING.md) —
first published EQ-Bench creative-writing v3 measurement of Inkling-Small (Elo 1545, ~96% of
the 975B Inkling's score), generated entirely on this stack.

## License

MIT. Upstream runtime and patches remain under their own licenses.
