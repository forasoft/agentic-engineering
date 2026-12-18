#!/usr/bin/env python3
"""FS-Bench speed and memory by context length (Ollama).

  python3 speed.py --models qwen3-coder:30b --contexts 8192,32768,131072

For each model and context size: fills the prompt with real code to ~90% of the context, asks for a
short answer (256 tokens), and records prompt processing tok/s, generation tok/s, load time,
model memory reported by Ollama and peak system memory in use. Writes results/speed-<timestamp>.jsonl
and prints a table. Long contexts on big models can take several minutes each.
"""
import argparse
import json
import os
import time

import fsbench_lib as L


def corpus():
    parts = []
    for root, _, files in os.walk(L.HERE):
        if "results" in root:
            continue
        for fn in sorted(files):
            if fn.endswith(".py") or fn.endswith(".json"):
                with open(os.path.join(root, fn), errors="replace") as f:
                    parts.append("# file: %s\n%s" % (fn, f.read()))
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="http://localhost:11434")
    ap.add_argument("--models", required=True)
    ap.add_argument("--contexts", default="8192,32768,131072")
    ap.add_argument("--fill", type=float, default=0.9, help="share of the context to fill with prompt")
    ap.add_argument("--chars-per-token", type=float, default=3.3)
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    text = corpus()
    os.makedirs(os.path.join(L.HERE, "results"), exist_ok=True)
    out_path = os.path.join(L.HERE, "results", "speed-%s.jsonl" % time.strftime("%Y%m%d-%H%M"))
    env = L.environment(base, "ollama")
    print("machine: %s, %s GB, macOS %s, Ollama %s" % (env.get("cpu"), env.get("memory_gb"), env.get("macos"),
                                                       env.get("ollama_version")))
    print("%-36s %8s %10s %10s %8s %9s %9s" % ("model", "ctx", "prompt_tok", "pp tok/s", "gen t/s", "model GB", "peak GB"))
    with open(out_path, "w") as out:
        out.write(json.dumps({"env": env}) + "\n")
        for model in [m.strip() for m in args.models.split(",") if m.strip()]:
            for ctx in [int(c) for c in args.contexts.split(",")]:
                want_chars = int(ctx * args.fill * args.chars_per_token)
                body = (text * (want_chars // max(1, len(text)) + 1))[:want_chars]
                msgs = [{"role": "user", "content": body + "\n\nIn one sentence: what kind of project is this code from?"}]
                L.ollama_unload(base, model)
                rec = {"model": model, "num_ctx": ctx, "error": None}
                try:
                    with L.MemSampler() as ms:
                        r = L.chat_ollama(base, model, msgs, 0.0, 1, ctx + 512, args.timeout, num_predict=256)
                    r.pop("content", None)
                    rec.update(r)
                    rec.update({"model_mem_gb": L.ollama_loaded_size_gb(base, model), "peak_used_gb": ms.peak_gb})
                except Exception as e:
                    rec["error"] = "%s: %s" % (type(e).__name__, str(e)[:300])
                out.write(json.dumps(rec) + "\n")
                out.flush()
                print("%-36s %8d %10s %10s %8s %9s %9s %s" % (model[:36], ctx, rec.get("prompt_tokens"), rec.get("prompt_tps"),
                                                              rec.get("gen_tps"), rec.get("model_mem_gb"), rec.get("peak_used_gb"),
                                                              rec["error"] or ""))
            L.ollama_unload(base, model)
    print("saved:", out_path)


if __name__ == "__main__":
    main()
