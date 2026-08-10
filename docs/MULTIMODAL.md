# Multimodal — vision works (at a price), audio does not (yet)

The model is multimodal on paper. On this stack, vision is a working mode with a measured
cost; audio is not ingested at all as of 2026-08-10. Both failure modes are silent — the
server returns 200 either way — so this page is as much about verification as configuration.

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

## Audio — status 2026-08-10: not ingested

Probed against the live text-only-mode server:

- `input_audio` content parts → **400**.
- `audio_url` content parts → **200, silently ignored**: a 5-beep clip and a 2-beep clip
  both answered "3"; `prompt_tokens` constant at 35 regardless of clip length. The vision
  trap, audio edition.

Open items, in order: rerun the probe under `--enable-multimodal` (untested — text-only mode
was serving during the probe); even if the request is then accepted, the audio-encoder wiring
for this model in this SGLang lane is unproven — only the vision path has been validated.

**Probe:** [`tools/audio_probe.py`](../tools/audio_probe.py) (stdlib only). It synthesizes
beep clips, asks the model to count them, and checks that `prompt_tokens` moves with clip
length. A constant `prompt_tokens` across different clips means your audio is being dropped,
whatever the status code says. An Elo of exactly 1200 from a bench harness and a constant
`prompt_tokens` from a multimodal request are the same genre of lie.
