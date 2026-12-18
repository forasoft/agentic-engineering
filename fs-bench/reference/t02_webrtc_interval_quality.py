def interval_quality(prev, curr):
    lost = max(0, curr["packetsLost"] - prev["packetsLost"])
    rcv = curr["packetsReceived"] - prev["packetsReceived"]
    total = lost + rcv
    loss = round(lost / total * 100, 2) if total > 0 else 0.0
    dt = (curr["timestamp"] - prev["timestamp"]) / 1000.0
    br = round((curr["bytesReceived"] - prev["bytesReceived"]) * 8 / dt / 1000, 1) if dt > 0 else 0.0
    return {"loss_pct": loss, "jitter_ms": round(curr["jitter"] * 1000, 1), "bitrate_kbps": br}
