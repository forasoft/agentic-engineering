#!/usr/bin/env python3
"""Price a coding-agent token log at public API list prices and show where the money goes.

Input: a CSV with columns date, cli, model, input_uncached, output, cache_write, cache_read
(the shape `ccusage daily --json` gives you after flattening; our December 2026 export is in data/).

    python3 token_cost.py data/token_usage_2026-12-01_18.csv
    python3 token_cost.py data/token_usage_2026-12-01_18.csv --model claude-opus-5-5
    python3 token_cost.py data/token_usage_2026-12-01_18.csv --model claude-opus-5-5 --dates 2026-12-12 2026-12-13

Prices are USD per 1M tokens, list prices checked on 2026-12-18. They change; edit PRICES.
Cache writes are billed differently for 5-minute and 1-hour TTL, and the logs do not say which
one a write used, so every cost comes out as a range: low = all 5-minute, high = all 1-hour.
These are list-price estimates, not invoices: we work on subscriptions.
"""
import argparse
import csv
from collections import defaultdict

# model: (input, output, cache_write_5m, cache_write_1h, cache_read)
PRICES = {
    "claude-opus-5-5":  (4.00, 20.00, 5.00, 8.00, 0.20),
    "claude-fable-5-2": (8.00, 40.00, 10.00, 16.00, 0.20),
    "claude-sonnet-5":  (2.00, 10.00, 2.50, 4.00, 0.20),
    "gpt-6.1-sol":      (2.00, 10.00, 0.00, 0.00, 0.10),  # cached input billed as cache_read
}
PARTS = ("input_uncached", "output", "cache_write", "cache_read")


def cost(model, t):
    p_in, p_out, p_w5, p_w1, p_rd = PRICES[model]
    base = (t["input_uncached"] * p_in + t["output"] * p_out + t["cache_read"] * p_rd) / 1e6
    return base + t["cache_write"] * p_w5 / 1e6, base + t["cache_write"] * p_w1 / 1e6


def split(model, t):
    """Share of tokens vs share of dollars per component (mid-point of the cache-write range)."""
    p_in, p_out, p_w5, p_w1, p_rd = PRICES[model]
    usd = {"input_uncached": t["input_uncached"] * p_in, "output": t["output"] * p_out,
           "cache_write": t["cache_write"] * (p_w5 + p_w1) / 2, "cache_read": t["cache_read"] * p_rd}
    tok_total, usd_total = sum(t[k] for k in PARTS), sum(usd.values())
    return {k: (t[k] / tok_total, usd[k] / usd_total) for k in PARTS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--model")
    ap.add_argument("--dates", nargs="*")
    a = ap.parse_args()
    tot = defaultdict(lambda: dict.fromkeys(PARTS, 0))
    for r in csv.DictReader(open(a.csv)):
        if a.model and r["model"] != a.model:
            continue
        if a.dates and r["date"] not in a.dates:
            continue
        for k in PARTS:
            tot[r["model"]][k] += int(r[k])
    lo_all = hi_all = 0.0
    for model, t in sorted(tot.items()):
        tokens = sum(t.values())
        if model not in PRICES:
            print(f"{model:18} {tokens/1e9:7.2f}B tokens  price unknown (subscription), skipped")
            continue
        lo, hi = cost(model, t)
        lo_all, hi_all = lo_all + lo, hi_all + hi
        print(f"{model:18} {tokens/1e9:7.2f}B tokens  ${lo:,.0f} - ${hi:,.0f}")
        for k, (ts, us) in split(model, t).items():
            print(f"    {k:15} {ts*100:5.1f}% of tokens  {us*100:5.1f}% of dollars")
    print(f"{'TOTAL (priced)':18} ${lo_all:,.0f} - ${hi_all:,.0f}")


if __name__ == "__main__":
    main()
