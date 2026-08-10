# Multimodal — vision and audio both work, behind the same flag

The model is multimodal for real: with `--enable-multimodal`, vision and audio are both
live end-to-end on this stack (audio verified 2026-08-10). In the default text-only mode,
both are **silently dropped** — the server returns 200 either way — so this page is as much
about verification as configuration.

## Vision recipe

Multimodal input is gated behind `--enable-multimodal` on the server. The upstream launcher
ships it **off**, and this repo's default config keeps it off. Details and measurements in
[WALLS.md §6](WALLS.md).

**Cost (n=32 probe, both configs on the live pair):**

```
text-only:      35.6 ± 1.4 tok/s · accept 3.89 ± 0.16
mm-enabled:     16.9 ± 0.9 tok/s · accept 3.53 ± 0.16
```

The tax is per forward pass and applies to requests with no images at all. Accept is
essentially unchanged — this is not a speculation regression. Run vision as a deliberate
mode: boot the mm config for a batch vision job, boot back after (boot is ~20–25 min).

**Verify it is actually seeing.** Without the flag, image parts return 200 and are silently
ignored — the model answers color questions from priors ("Black"/"White") and `prompt_tokens`
shows zero image contribution. After enabling, send an `image_url` data-URI question a blind
model can't answer and check two things: the answer is grounded, and `prompt_tokens` is far
above the text-only count. If `prompt_tokens` doesn't move, the image never reached the model.

## Audio — works under `--enable-multimodal` (verified 2026-08-10)

With the flag on, the audio path is live end-to-end — `audio_url` data-URI WAV parts,
measured on the live pair:

```
 2s clip / 1 beep   → prompt_tokens  74 · count correct
 6s clip / 3 beeps  → prompt_tokens 154 · count correct
12s clip / 4 beeps  → prompt_tokens 274 · count correct
pitch discrimination (440 vs 660 Hz): correct
```

Audio tokenizes at **~20 tokens/second** plus text overhead. At that rate the 1M window
holds ~14.5 hours of audio. The same 2× text-throughput tax as vision applies — run
listening as a deliberate mode, not the default.

In the default text-only mode, audio fails silently:

- `input_audio` content parts → **400**.
- `audio_url` content parts → **200, silently ignored**: beep clips answered from priors,
  `prompt_tokens` constant regardless of content. The vision trap, audio edition.

**Probe:** [`tools/audio_probe.py`](../tools/audio_probe.py) (stdlib only). It synthesizes
beep clips of *different durations* and checks that `prompt_tokens` scales with duration and
the counts are grounded. Duration variation is load-bearing: equal-length clips tokenize
identically and cannot discriminate — the first version of this probe was fooled exactly that
way. An Elo of exactly 1200 from a bench harness and a non-scaling `prompt_tokens` from a
multimodal request are the same genre of lie.
