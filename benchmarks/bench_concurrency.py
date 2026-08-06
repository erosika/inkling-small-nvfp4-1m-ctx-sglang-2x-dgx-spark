import json, time, urllib.request, threading, sys

URL = "http://127.0.0.1:30000/generate"
SEED = "In distributed systems, consensus protocols such as Raft and Paxos exist to answer a deceptively simple question: how can a group of machines agree on a single value when any of them may fail at any moment, and messages between them"

def one(results, i, temp):
    body = {"text": SEED, "sampling_params": {"temperature": temp, "max_new_tokens": 128}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.load(r)
    dt = time.perf_counter() - t0
    m = d["meta_info"]
    results[i] = (m["completion_tokens"], dt, m.get("spec_verify_ct", 0))

for c in [1, 2, 4, 8, 16]:
    results = {}
    threads = [threading.Thread(target=one, args=(results, i, 0.0)) for i in range(c)]
    t0 = time.perf_counter()
    [t.start() for t in threads]; [t.join() for t in threads]
    wall = time.perf_counter() - t0
    toks = sum(r[0] for r in results.values())
    print(f"c={c:2d}  aggregate {toks/wall:6.1f} tok/s  per-stream {toks/wall/c:5.1f}  wall {wall:.1f}s", flush=True)

print("--- temp sensitivity (c=1, n=4 each) ---", flush=True)
for temp in [0.0, 0.6, 1.0]:
    tps = []
    for _ in range(4):
        results = {}
        one(results, 0, temp)
        tk, dt, _ = results[0]
        tps.append(tk/dt)
    print(f"temp={temp}  mean {sum(tps)/len(tps):5.1f} tok/s  (n=4)", flush=True)
