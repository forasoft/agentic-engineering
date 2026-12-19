#!/usr/bin/env python3
"""FS-Bench tool calling on cloud APIs: the same agent on OpenAI and Anthropic behind one provider layer.

  export OPENAI_API_KEY=...  ANTHROPIC_API_KEY=...
  python3 toolcall_api.py --openai-model <model> --anthropic-model <model> --runs 3 \
      --price openai=<usd_in_per_mtok>,<usd_out_per_mtok> --price anthropic=<in>,<out>

Two parts:
  1. single-call: the 8 scenarios from toolcall/scenarios.json, scored exactly like run.py
  2. agent loop: 3 multi-step incidents on a simulated video platform (tools return canned data);
     success = the agent reaches the required final actions with valid arguments within 8 steps
Records validity, latency per call, steps, tokens and cost (from --price; prices change, pass today's).
Keys are read from the environment and never written to disk. Standard library only.
Writes results/toolcall-api-<timestamp>.jsonl.
"""
import argparse
import json
import os
import time
import urllib.request

import fsbench_lib as L

# ------------------------------------------------------------------ provider layer


class Provider:
    name = ""

    def call(self, system, messages, tools):
        """Return (tool_calls [{'id','name','arguments'(dict)}], text, usage {'in','out'}, latency_s)."""
        raise NotImplementedError

    def tool_result_messages(self, assistant_raw, results):
        raise NotImplementedError


def _post(url, headers, payload, timeout=300):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers=dict(headers, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, model, base="https://api.openai.com/v1"):
        self.model, self.base = model, base
        self.key = os.environ["OPENAI_API_KEY"]

    def call(self, system, messages, tools):
        t0 = time.time()
        r = _post(self.base + "/chat/completions", {"Authorization": "Bearer " + self.key},
                  {"model": self.model, "messages": [{"role": "system", "content": system}] + messages, "tools": tools})
        lat = time.time() - t0
        msg = r["choices"][0]["message"]
        calls = []
        for c in msg.get("tool_calls") or []:
            try:
                args = json.loads(c["function"]["arguments"] or "{}")
            except ValueError:
                args = c["function"]["arguments"]
            calls.append({"id": c["id"], "name": c["function"]["name"], "arguments": args})
        u = r.get("usage") or {}
        return calls, msg.get("content") or "", {"in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0)}, lat, msg

    def tool_result_messages(self, assistant_raw, results):
        out = [assistant_raw]
        for cid, content in results:
            out.append({"role": "tool", "tool_call_id": cid, "content": json.dumps(content)})
        return out


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model, base="https://api.anthropic.com/v1"):
        self.model, self.base = model, base
        self.key = os.environ["ANTHROPIC_API_KEY"]

    @staticmethod
    def _tools(tools):
        return [{"name": t["function"]["name"], "description": t["function"]["description"],
                 "input_schema": t["function"]["parameters"]} for t in tools]

    def call(self, system, messages, tools):
        t0 = time.time()
        r = _post(self.base + "/messages", {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
                  {"model": self.model, "max_tokens": 1024, "system": system, "messages": messages,
                   "tools": self._tools(tools)})
        lat = time.time() - t0
        calls, text = [], ""
        for b in r.get("content", []):
            if b["type"] == "tool_use":
                calls.append({"id": b["id"], "name": b["name"], "arguments": b["input"]})
            elif b["type"] == "text":
                text += b["text"]
        u = r.get("usage") or {}
        return calls, text, {"in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0)}, lat, \
            {"role": "assistant", "content": r.get("content", [])}

    def tool_result_messages(self, assistant_raw, results):
        return [assistant_raw, {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": cid, "content": json.dumps(content)} for cid, content in results]}]


# ------------------------------------------------------------------ simulated platform for the agent loop

INCIDENTS = [
    {"id": "ag01_black_camera",
     "user": "Camera cam-12 shows a black screen. Find out why, and if it is a server-side problem, open a "
             "ticket for the right team with a fitting priority.",
     "world": {"get_camera_status": {"cam-12": {"online": True, "stream": "no frames", "last_error": "RTSP 401 after credential rotation"}},
               "search_logs": {"default": ["12:01 rtsp-ingest cam-12 401 Unauthorized", "12:02 rtsp-ingest cam-12 retry 5/5 failed"]}},
     "need": [("get_camera_status", {"camera_id": "cam-12"}),
              ("create_ticket", {"component": ["streaming", "other"], "priority": ["high", "medium"]})]},
    {"id": "ag02_buffering",
     "user": "Viewers of live-7 on mobile complain about buffering. Check the media-server logs for the last 15 "
             "minutes and, if you see bandwidth problems, lower the stream bitrate to 1200 kbps.",
     "world": {"search_logs": {"default": ["live-7 viewers p50 downlink 1.4 Mbps", "live-7 rebuffer ratio 9%",
                                           "live-7 encoder output 3500 kbps"]}},
     "need": [("search_logs", {"service": ["media-server"], "since_minutes": [15]}),
              ("set_bitrate", {"stream_id": ["live-7"], "kbps": [1200]})]},
    {"id": "ag03_no_action",
     "user": "Quick question before the meeting: what usually causes ICE failures behind corporate firewalls? "
             "No need to touch anything.",
     "world": {},
     "need": []},
]


def execute(world, name, args):
    if name == "get_camera_status":
        return world.get(name, {}).get(args.get("camera_id"), {"error": "unknown camera"})
    if name == "search_logs":
        return {"lines": world.get(name, {}).get("default", [])}
    if name in ("restart_stream", "set_bitrate", "create_ticket"):
        return {"ok": True}
    return {"error": "unknown tool"}


def met(need, calls):
    for want_name, want_args in need:
        hit = False
        for c in calls:
            if c["name"] != want_name or not isinstance(c["arguments"], dict):
                continue
            ok = True
            for k, v in want_args.items():
                allowed = v if isinstance(v, list) else [v]
                if c["arguments"].get(k) not in allowed:
                    ok = False
            hit = hit or ok
        if not hit:
            return False, "missing %s %s" % (want_name, want_args)
    return True, "ok"


# ------------------------------------------------------------------ main


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--openai-model")
    ap.add_argument("--anthropic-model")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--price", action="append", default=[], help="provider=usd_in_per_mtok,usd_out_per_mtok")
    args = ap.parse_args()

    prices = {}
    for p in args.price:
        k, v = p.split("=")
        a, b = v.split(",")
        prices[k] = (float(a), float(b))
    provs = []
    if args.openai_model:
        provs.append(OpenAIProvider(args.openai_model))
    if args.anthropic_model:
        provs.append(AnthropicProvider(args.anthropic_model))
    if not provs:
        raise SystemExit("pass --openai-model and/or --anthropic-model")

    tc = json.load(open(os.path.join(L.HERE, "toolcall", "scenarios.json")))
    os.makedirs(os.path.join(L.HERE, "results"), exist_ok=True)
    path = os.path.join(L.HERE, "results", "toolcall-api-%s.jsonl" % time.strftime("%Y%m%d-%H%M"))
    cost = lambda prov, u: round((u["in"] * prices[prov][0] + u["out"] * prices[prov][1]) / 1e6, 6) if prov in prices else None

    with open(path, "w") as out:
        out.write(json.dumps({"env": L.environment("", "api"), "models": {p.name: p.model for p in provs},
                              "prices_usd_per_mtok": prices}) + "\n")
        for run in range(1, args.runs + 1):
            for prov in provs:
                for s in tc["scenarios"]:
                    rec = {"provider": prov.name, "model": prov.model, "kind": "single", "item": s["id"], "run": run}
                    try:
                        calls, text, u, lat, _ = prov.call(tc["system"], [{"role": "user", "content": s["user"]}], tc["tools"])
                        oa = [{"function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
                        rec["pass"], rec["reason"] = L.score_tool_call(oa, s["expect"], tc["tools"])
                        rec.update({"latency_s": round(lat, 2), "in": u["in"], "out": u["out"], "cost_usd": cost(prov.name, u)})
                    except Exception as e:
                        rec.update({"pass": False, "error": "%s: %s" % (type(e).__name__, str(e)[:300])})
                    out.write(json.dumps(rec) + "\n")
                    out.flush()
                    print("  %-9s run %d %-22s %s" % (prov.name, run, s["id"], "PASS" if rec.get("pass") else "fail"))
                for inc in INCIDENTS:
                    rec = {"provider": prov.name, "model": prov.model, "kind": "agent", "item": inc["id"], "run": run}
                    msgs = [{"role": "user", "content": inc["user"]}]
                    all_calls, usage, lats, invalid = [], {"in": 0, "out": 0}, [], 0
                    try:
                        for step in range(8):
                            calls, text, u, lat, raw = prov.call(tc["system"], msgs, tc["tools"])
                            usage["in"] += u["in"]
                            usage["out"] += u["out"]
                            lats.append(lat)
                            if not calls:
                                break
                            results = []
                            for c in calls:
                                schema = next((t["function"]["parameters"] for t in tc["tools"]
                                               if t["function"]["name"] == c["name"]), None)
                                if schema is None or not isinstance(c["arguments"], dict) or L._schema_ok(c["arguments"], schema):
                                    invalid += 1
                                all_calls.append(c)
                                results.append((c["id"], execute(inc["world"], c["name"], c["arguments"] if isinstance(c["arguments"], dict) else {})))
                            msgs += prov.tool_result_messages(raw, results)
                        ok, why = met(inc["need"], all_calls)
                        if not inc["need"] and all_calls:
                            ok, why = False, "acted when no action was needed"
                        rec.update({"pass": ok and invalid == 0, "reason": why if invalid == 0 else "%d invalid calls" % invalid,
                                    "steps": len(lats), "tool_calls": [c["name"] for c in all_calls],
                                    "latency_s_total": round(sum(lats), 2), "in": usage["in"], "out": usage["out"],
                                    "cost_usd": cost(prov.name, usage)})
                    except Exception as e:
                        rec.update({"pass": False, "error": "%s: %s" % (type(e).__name__, str(e)[:300])})
                    out.write(json.dumps(rec) + "\n")
                    out.flush()
                    print("  %-9s run %d %-22s %s" % (prov.name, run, inc["id"], "PASS" if rec.get("pass") else "fail"))
    rows = [json.loads(l) for l in open(path)][1:]
    print("\n%-10s %-7s %7s %12s %10s" % ("provider", "kind", "pass %", "median lat s", "cost $"))
    for pn in sorted(set(r["provider"] for r in rows)):
        for kind in ("single", "agent"):
            rs = [r for r in rows if r["provider"] == pn and r["kind"] == kind]
            if not rs:
                continue
            lat = sorted(r.get("latency_s") or r.get("latency_s_total") or 0 for r in rs)
            c = sum(r.get("cost_usd") or 0 for r in rs)
            print("%-10s %-7s %7.1f %12.2f %10s" % (pn, kind, 100.0 * sum(bool(r.get("pass")) for r in rs) / len(rs),
                                                     lat[len(lat) // 2], round(c, 4) if prices else "n/a"))
    print("saved:", path)


if __name__ == "__main__":
    main()
