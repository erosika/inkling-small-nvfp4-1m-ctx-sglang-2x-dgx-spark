#!/usr/bin/env python3
"""Does the serving stack ingest audio? Synthesizes beep clips of DIFFERENT durations,
asks the model to count beeps, and checks that prompt_tokens scales with duration.
Scaling prompt_tokens + grounded answers = audio is reaching the model. Constant
prompt_tokens = silently dropped, whatever the status code said. Clips must differ
in duration — equal-length clips tokenize identically and cannot discriminate
(the first version of this probe was fooled exactly that way).

usage: audio_probe.py [endpoint]   (default http://localhost:30000)"""

import base64
import io
import json
import math
import struct
import sys
import urllib.request
import wave

ENDPOINT = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:30000"
SR = 16000


def clip(times, seconds=3) -> str:
    xs = [0.0] * int(SR * seconds)
    for k, t0 in enumerate(times):
        f = 440 + 220 * k
        for i in range(int(t0 * SR), min(len(xs), int((t0 + 0.2) * SR))):
            xs[i] = 0.6 * math.sin(2 * math.pi * f * (i / SR))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(struct.pack(f"<{len(xs)}h", *(round(x * 32767) for x in xs)))
    return base64.b64encode(buf.getvalue()).decode()


def ask(b64: str, q: str):
    req = urllib.request.Request(
        f"{ENDPOINT}/v1/chat/completions",
        data=json.dumps({"model": "inkling-small", "temperature": 0, "max_tokens": 600,
                         "messages": [{"role": "user", "content": [
                             {"type": "text", "text": q},
                             {"type": "audio_url", "audio_url": {"url": f"data:audio/wav;base64,{b64}"}},
                         ]}]}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.load(r)
    return d["usage"]["prompt_tokens"], d["choices"][0]["message"]["content"].strip()


Q = "How many beeps are in this audio clip? Answer with just the number."
results = []
for seconds, times in ((2, [0.5]), (6, [0.5, 2.0, 4.0]), (12, [1.0, 5.0, 9.0, 11.0])):
    pt, ans = ask(clip(times, seconds), Q)
    ok = str(len(times)) in ans
    results.append((seconds, pt, ok))
    print(f"{seconds}s / {len(times)} beeps → prompt_tokens={pt} answer={ans!r} {'✓' if ok else '✗'}")

tokens_scale = results[0][1] < results[1][1] < results[2][1]
grounded = sum(1 for _, _, ok in results if ok) >= 2
if tokens_scale and grounded:
    print("VERDICT: audio INGESTED — prompt_tokens scales with duration, answers grounded.")
    raise SystemExit(0)
if not tokens_scale:
    print("VERDICT: audio SILENTLY IGNORED — prompt_tokens does not scale with duration (WALLS §6 pattern).")
else:
    print("VERDICT: INCONCLUSIVE — tokens scale but answers ungrounded; encoder may be mis-wired.")
raise SystemExit(1)
