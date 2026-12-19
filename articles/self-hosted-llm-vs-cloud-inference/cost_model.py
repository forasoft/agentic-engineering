#!/usr/bin/env python3
"""Self-hosted LLM vs cloud inference: break-even cost model.

Fora Soft, checked 2026-12-19. Prices are list prices read on that date
(sources in README.md). Change PRICES / FIXED to your own numbers.

Usage: python3 cost_model.py            # prints tables, writes results.json
"""
import json

HOURS_PER_MONTH = 730

# Our real workload: DeepSeek v4.1 Flash agents (developer + tester) via
# Multica -> OpenCode -> Ollama Cloud, local ccusage logs, 2026-12-16..18
# (18 Dec is a partial day, so this is a lower bound).
OUR_WORKLOAD = {
    "label": "Fora Soft agent pipeline, 3 days (DeepSeek v4.1 Flash)",
    "days": 3,
    "fresh_input": 22_875_202,
    "cache_read": 1_490_335_790,
    "output": 7_422_334,
}

# A typical chat / RAG request without prefix caching: 8k in, 1k out.
CHAT_WORKLOAD = {"label": "Chat/RAG mix without cache (8k in / 1k out)",
                 "fresh_input": 8_000, "cache_read": 0, "output": 1_000}

# USD per 1M tokens: (fresh input, cached input, output). Read 2026-12-19.
PRICES = {
    "deepseek-v4.1-flash, peak (Ollama Cloud / DeepSeek API)": (0.30, 0.006, 1.20),
    "deepseek-v4.1-flash, off-peak": (0.15, 0.003, 0.60),
    "gpt-oss:120b (Ollama Cloud)": (0.15, 0.014, 0.60),
    "Claude Opus 5.5 (Anthropic API, cache write not counted)": (4.00, 0.20, 20.00),
}

# Fixed monthly cost of self-hosting, USD. Assumptions are explicit.
ELECTRICITY_USD_KWH = 0.1387  # EIA, US commercial average, 2026 YTD
FIXED = {
    "1x H100 rented 24/7, $2.69/GPU-h (low end, Oct-Dec 2026)": 2.69 * HOURS_PER_MONTH,
    "1x H100 rented 24/7, $4.39/GPU-h (Runpod Secure, Dec 2026)": 4.39 * HOURS_PER_MONTH,
    # 2x used RTX 3090 at $1,626 + ~$1,500 for the rest of the box, 36 months,
    # 0.9 kW at full load 24/7.
    "Own 2x RTX 3090 box, 36-mo amortization + power": (2 * 1626 + 1500) / 36
        + 0.9 * HOURS_PER_MONTH * ELECTRICITY_USD_KWH,
}
# People: 0.1 FTE of an engineer at an assumed $12,000/month loaded cost.
OPS_USD_MONTH = 0.1 * 12_000


def cost(w, p):
    fi, ci, out = p
    return (w["fresh_input"] * fi + w["cache_read"] * ci + w["output"] * out) / 1e6


def total(w):
    return w["fresh_input"] + w["cache_read"] + w["output"]


def blended(w, p):
    return cost(w, p) / total(w) * 1e6  # USD per 1M tokens


def main():
    res = {"workloads": {}, "fixed": FIXED, "ops_usd_month": OPS_USD_MONTH}
    for w in (OUR_WORKLOAD, CHAT_WORKLOAD):
        rows = {}
        for name, p in PRICES.items():
            rows[name] = {"blended_usd_per_1m": round(blended(w, p), 5)}
            if w is OUR_WORKLOAD:
                c = cost(w, p)
                rows[name]["cost_3_days"] = round(c, 2)
                rows[name]["cost_month_30d"] = round(c / w["days"] * 30, 2)
        res["workloads"][w["label"]] = rows
    monthly_tokens = total(OUR_WORKLOAD) / OUR_WORKLOAD["days"] * 30
    res["our_monthly_tokens"] = monthly_tokens
    res["our_avg_tokens_per_sec"] = total(OUR_WORKLOAD) / (OUR_WORKLOAD["days"] * 86400)
    be = {}
    ref = PRICES["deepseek-v4.1-flash, peak (Ollama Cloud / DeepSeek API)"]
    for fname, fixed in FIXED.items():
        for w in (OUR_WORKLOAD, CHAT_WORKLOAD):
            for with_ops in (False, True):
                f = fixed + (OPS_USD_MONTH if with_ops else 0)
                tok = f / blended(w, ref) * 1e6  # tokens per month
                be[f"{fname} | {w['label']} | ops={with_ops}"] = {
                    "fixed_usd_month": round(f, 0),
                    "break_even_tokens_month_billion": round(tok / 1e9, 2),
                    "avg_tokens_per_sec_needed": round(tok / (30 * 86400)),
                }
    res["break_even_vs_deepseek_peak"] = be
    json.dump(res, open("results.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
