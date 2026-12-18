import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

def snap(ts, rcv, lost, b, j):
    return {"timestamp": ts, "packetsReceived": rcv, "packetsLost": lost, "bytesReceived": b, "jitter": j}


def cases(f):
    r = f(snap(1000, 1000, 10, 500000, 0.004), snap(3000, 1950, 60, 1000000, 0.0123))
    close(r["loss_pct"], 5.0, 0.005, "loss_pct normal")
    close(r["jitter_ms"], 12.3, 0.05, "jitter_ms")
    close(r["bitrate_kbps"], 2000.0, 0.05, "bitrate_kbps")
    r = f(snap(0, 100, 20, 0, 0.001), snap(1000, 300, 15, 125000, 0.0006))
    close(r["loss_pct"], 0.0, 0.005, "negative lost delta clamps to 0")
    close(r["bitrate_kbps"], 1000.0, 0.05, "bitrate 1s")
    close(r["jitter_ms"], 0.6, 0.05, "small jitter")
    r = f(snap(5000, 500, 5, 1000, 0.002), snap(5000, 500, 5, 1000, 0.002))
    close(r["loss_pct"], 0.0, 0.005, "no packets")
    close(r["bitrate_kbps"], 0.0, 0.05, "zero interval")
    r = f(snap(0, 0, 0, 0, 0.0), snap(2000, 997, 3, 250000, 0.0))
    close(r["loss_pct"], 0.3, 0.005, "loss rounding")


main("interval_quality", cases)
