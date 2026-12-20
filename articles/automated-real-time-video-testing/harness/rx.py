#!/usr/bin/env python3
"""Capture side of the live test: receives MPEG-TS over UDP, writes the bytes to
capture.ts and logs, for every datagram, the byte offset where it starts in
capture.ts and the wallclock time it arrived (capture_arrivals.csv).
usage: rx.py port outdir seconds"""
import socket, sys, time
port, out, dur = int(sys.argv[1]), sys.argv[2], float(sys.argv[3])
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
s.bind(("127.0.0.1", port)); s.settimeout(0.5)
f = open(out + "/capture.ts", "wb"); log = open(out + "/capture_arrivals.csv", "w"); log.write("byte_offset,arrival_wallclock\n")
off, t_end, first = 0, time.time() + dur, None
while time.time() < t_end:
    try: d, _ = s.recvfrom(65536)
    except socket.timeout:
        continue
    now = time.time(); first = first or now
    log.write(f"{off},{now:.6f}\n"); f.write(d); off += len(d)
f.close(); log.close()
