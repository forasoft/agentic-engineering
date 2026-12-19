#!/usr/bin/env python3
"""Repeat the two checks agents depend on most (tool calling, strict JSON schema) N times
and count how often the output is both well-formed and correct. Fora Soft 2026-12-19, MIT."""
import argparse, json
from openai import OpenAI
from compat_test import TOOLS, SCHEMA
ap = argparse.ArgumentParser(); ap.add_argument("--base-url", required=True); ap.add_argument("--model", required=True)
ap.add_argument("-n", type=int, default=20); ap.add_argument("--out", default="repeat_results.json"); a = ap.parse_args()
c = OpenAI(base_url=a.base_url, api_key="not-needed", timeout=300)
res = {"tools_wellformed": 0, "tools_correct": 0, "schema_valid": 0, "schema_height_720": 0, "n": a.n}
for i in range(a.n):
    r = c.chat.completions.create(model=a.model, tools=TOOLS, temperature=0.7, max_tokens=200, messages=[{"role": "user",
        "content": "What is the bitrate of stream cam-17 right now?"}])
    tc = r.choices[0].message.tool_calls
    if tc:
        try:
            args = json.loads(tc[0].function.arguments); res["tools_wellformed"] += 1
            res["tools_correct"] += int(tc[0].function.name == "get_stream_bitrate" and args.get("stream_id") == "cam-17")
        except Exception:
            pass
    r = c.chat.completions.create(model=a.model, temperature=0.7, max_tokens=120,
        response_format={"type": "json_schema", "json_schema": SCHEMA},
        messages=[{"role": "user", "content": "Name one 720p HLS rendition: height, bitrate in kbps, codec."}])
    try:
        d = json.loads(r.choices[0].message.content)
        if set(d) == {"height", "bitrate_kbps", "codec"}:
            res["schema_valid"] += 1; res["schema_height_720"] += int(d["height"] == 720)
    except Exception:
        pass
json.dump(res, open(a.out, "w"), indent=1); print(res)
