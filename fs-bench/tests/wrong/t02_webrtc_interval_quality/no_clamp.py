def interval_quality(prev, curr):
    lost = curr["packetsLost"] - prev["packetsLost"]
    rcv = curr["packetsReceived"] - prev["packetsReceived"]
    total = lost + rcv
    dt = (curr["timestamp"] - prev["timestamp"]) / 1000.0
    return {"loss_pct": round(lost / total * 100, 2) if total else 0.0, "jitter_ms": round(curr["jitter"] * 1000, 1),
            "bitrate_kbps": round((curr["bytesReceived"] - prev["bytesReceived"]) * 8 / dt / 1000, 1) if dt > 0 else 0.0}
