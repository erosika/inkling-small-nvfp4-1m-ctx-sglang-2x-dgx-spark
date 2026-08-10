#!/usr/bin/env python3
"""Does the serving stack ingest audio? Synthesizes beep clips, asks the model to
count them, and checks that prompt_tokens moves with clip length. If prompt_tokens
is constant across clips, the audio never reached the model — whatever the status
code said. See docs/MULTIMODAL.md for the current verdict on this stack.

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


def clip(times) -> str:
    xs = [0.0] * (SR * 3)
    for k, t0 in enumerate(times):
        f = 440 + 220 * k
        for i in range(int(t0 * SR), int((t0 + 0.2) * SR)):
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
for times in ([0.2, 0.8, 1.4, 2.0, 2.6], [0.5, 1.8]):
    pt, ans = ask(clip(times), Q)
    ok = str(len(times)) in ans
    results.append((len(times), pt, ans, ok))
    print(f"{len(times)} beeps → prompt_tokens={pt} answer={ans!r} {'✓' if ok else '✗'}")

tokens = {pt for _, pt, _, _ in results}
if all(ok for *_, ok in results) and len(tokens) > 1:
    print("VERDICT: audio INGESTED — counts track content and tokens scale with clip. Listening mode is real.")
    sys.exit(0)
if len(tokens) == 1:
    print("VERDICT: audio SILENTLY IGNORED — constant prompt_tokens, answers are guesses (WALLS §6 pattern).")
    sys.exit(1)
print("VERDICT: ambiguous — tokens moved but answers wrong; encoder may run without comprehension.")
sys.exit(1)
