#!/usr/bin/env python3
"""User-space network emulator (netem-like) for UDP: forwards packets from
IN_PORT to OUT_PORT adding delay, jitter, a delay ramp and random loss.
Writes the wallclock time of the first packet seen (the sender anchor).
usage: relay.py in_port out_port profile anchor.json duration_s"""
import socket, sys, time, heapq, random, json
inp, outp, prof, anchor_path, dur = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], float(sys.argv[5])
P = {"clean": {}, "jitter20": {"jitter": 0.020}, "delay300": {"delay": 0.300},
     "delay_ramp": {"ramp": (10.0, 30.0, 0.500)}, "loss3": {"loss": 0.03}}[prof]
random.seed(42)
rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rx.bind(("127.0.0.1", inp)); rx.settimeout(0.002)
tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
q, t0, seq, last_due = [], None, 0, 0.0
stats = {"in": 0, "out": 0, "lost": 0}
while True:
    now = time.time()
    if t0 and now - t0 > dur + 3: break
    try:
        data, _ = rx.recvfrom(65536)
        now = time.time()
        if t0 is None:
            t0 = now; json.dump({"anchor_wallclock": t0, "profile": prof}, open(anchor_path, "w"))
        stats["in"] += 1
        if random.random() < P.get("loss", 0): stats["lost"] += 1
        else:
            d = P.get("delay", 0.0) + random.uniform(0, P.get("jitter", 0.0))
            if "ramp" in P:
                a, b, mx = P["ramp"]; el = now - t0
                d += mx * min(1.0, max(0.0, (el - a) / (b - a)))
            due = max(now + d, last_due)   # FIFO queue: delay varies, packets are never reordered
            last_due = due; heapq.heappush(q, (due, seq, data)); seq += 1
    except socket.timeout:
        pass
    now = time.time()
    while q and q[0][0] <= now:
        _, _, data = heapq.heappop(q); tx.sendto(data, ("127.0.0.1", outp)); stats["out"] += 1
json.dump({**json.load(open(anchor_path)), **stats}, open(anchor_path, "w"))
