#!/usr/bin/env python3
"""Cost per accepted feature (CPAF) — a small model, Fora Soft, 2026-12-19.

CPAF = expected attempts x (tokens per attempt + human review per check)
     + expected returns x human rework/coordination per return
     (+ CI, infra, escaped defects if you track them)

With a first-pass acceptance rate p and independent retries, expected attempts = 1/p
and expected returns = 1/p - 1. All money inputs are illustrative defaults: replace them
with your own rate card and logs.
"""
import argparse, json

def cpaf(p, tokens=5.0, review_min=20, rework_min=15, rate=100.0, ci=0.0, escaped=0.0):
    attempts = 1.0 / p
    returns = attempts - 1.0
    tok = attempts * tokens
    review = attempts * review_min / 60 * rate
    rework = returns * rework_min / 60 * rate
    total = tok + review + rework + attempts * ci + escaped
    return {"p": p, "attempts": round(attempts, 3), "returns": round(returns, 3),
            "tokens": round(tok, 2), "review": round(review, 2), "rework": round(rework, 2),
            "total": round(total, 2), "token_share": round(tok / total, 3)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--p", type=float, default=0.537, help="first-pass acceptance rate (0..1)")
    ap.add_argument("--tokens", type=float, default=5.0, help="USD of tokens per attempt")
    ap.add_argument("--review-min", type=float, default=20)
    ap.add_argument("--rework-min", type=float, default=15)
    ap.add_argument("--rate", type=float, default=100.0, help="loaded USD per engineer hour")
    ap.add_argument("--sweep", action="store_true", help="print CPAF for p = 0.3..0.9")
    a = ap.parse_args()
    kw = dict(tokens=a.tokens, review_min=a.review_min, rework_min=a.rework_min, rate=a.rate)
    if a.sweep:
        print(json.dumps([cpaf(p / 100, **kw) for p in range(30, 95, 5)], indent=1))
    else:
        print(json.dumps(cpaf(a.p, **kw), indent=1))
