#!/usr/bin/env python3
"""Recompute API-list-price cost of agentic coding from ccusage-style token logs.
Fora Soft, checked 2026-12-19. Prices are USD per 1M tokens, list price on 2026-12-18.
Cache writes are not split 5-min vs 1-hour in the logs, so cost is a [low, high] range."""
import csv, sys, json, collections

PRICES = {  # input, output, cache_write_5m, cache_write_1h, cache_read
    "claude-opus-5-5":  (4.0, 20.0, 5.0, 8.0, 0.20),
    "claude-fable-5-2": (8.0, 40.0, 10.0, 16.0, 0.20),
    "claude-sonnet-5":  (2.0, 10.0, 2.5, 4.0, 0.20),
    "gpt-6.1-sol":      (2.0, 10.0, 0.0, 0.0, 0.10),
}

def cost(model, inp, out, cw, cr):
    p = PRICES.get(model)
    if not p:
        return None
    base = inp*p[0] + out*p[1] + cr*p[4]
    return ((base + cw*p[2]) / 1e6, (base + cw*p[3]) / 1e6,
            {"input": inp*p[0]/1e6, "output": out*p[1]/1e6,
             "cache_write": (cw*p[2]/1e6, cw*p[3]/1e6), "cache_read": cr*p[4]/1e6})

def main(path):
    rows = list(csv.DictReader(open(path)))
    by_model = collections.defaultdict(lambda: [0, 0, 0, 0])
    by_day = collections.defaultdict(lambda: [0.0, 0.0, 0])
    for r in rows:
        t = [int(r[k]) for k in ("input", "output", "cache_write", "cache_read")]
        m = r["model"]
        for i in range(4):
            by_model[m][i] += t[i]
        c = cost(m, *t)
        if c and m == "claude-opus-5-5":
            by_day[r["date"]][0] += c[0]; by_day[r["date"]][1] += c[1]; by_day[r["date"]][2] += sum(t)
    out = {"by_model": {}, "opus_by_day": by_day}
    tot = [0.0, 0.0]
    for m, t in sorted(by_model.items()):
        c = cost(m, *t)
        entry = {"tokens": sum(t), "input": t[0], "output": t[1], "cache_write": t[2], "cache_read": t[3]}
        if c:
            entry.update(cost_low=round(c[0], 2), cost_high=round(c[1], 2), parts=c[2])
            tot[0] += c[0]; tot[1] += c[1]
        out["by_model"][m] = entry
    out["priced_total"] = [round(tot[0], 2), round(tot[1], 2)]
    json.dump(out, sys.stdout, indent=1, default=str)

if __name__ == "__main__":
    main(sys.argv[1])
