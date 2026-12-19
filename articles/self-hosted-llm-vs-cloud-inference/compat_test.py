#!/usr/bin/env python3
"""OpenAI-compatible API check: run the unchanged OpenAI Python SDK against any
endpoint by swapping base_url. Each check prints PASS / FAIL / ERROR.

  python3 compat_test.py --base-url http://127.0.0.1:8080/v1 --model local
  OPENAI_API_KEY=... python3 compat_test.py --base-url https://ollama.com/v1 --model gpt-oss:120b
Fora Soft, 2026-12-19. MIT.
"""
import argparse, json, time
from openai import OpenAI

TOOLS = [{"type": "function", "function": {
    "name": "get_stream_bitrate",
    "description": "Return the current bitrate of a live video stream in kbps.",
    "parameters": {"type": "object", "properties": {
        "stream_id": {"type": "string"}}, "required": ["stream_id"]}}}]
SCHEMA = {"name": "hls_rendition", "strict": True, "schema": {
    "type": "object", "additionalProperties": False,
    "properties": {"height": {"type": "integer"}, "bitrate_kbps": {"type": "integer"},
                   "codec": {"type": "string", "enum": ["h264", "hevc", "av1"]}},
    "required": ["height", "bitrate_kbps", "codec"]}}
MSG = [{"role": "user", "content": "Name one 720p HLS rendition: height, bitrate in kbps, codec."}]


def run(name, fn, results):
    t = time.time()
    try:
        ok, note = fn()
        status = "PASS" if ok else "FAIL"
    except Exception as e:  # noqa
        status, note = "ERROR", f"{type(e).__name__}: {str(e)[:160]}"
    results.append({"check": name, "status": status, "note": note,
                    "seconds": round(time.time() - t, 2)})
    print(f"{status:5} {name}: {note}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--out", default="compat_results.json")
    a = ap.parse_args()
    c = OpenAI(base_url=a.base_url, api_key=a.api_key or "not-needed", timeout=300)
    m = a.model
    R = []

    def basic():
        r = c.chat.completions.create(model=m, messages=[{"role": "user", "content": "Say OK."}], max_tokens=8)
        return bool(r.choices[0].message.content), f"content={r.choices[0].message.content!r}, usage={r.usage.total_tokens if r.usage else None}"

    def max_completion_tokens():
        r = c.chat.completions.create(model=m, messages=MSG, max_completion_tokens=5)
        n = r.usage.completion_tokens if r.usage else None
        return n is not None and n <= 5, f"completion_tokens={n} (limit 5)"

    def stream():
        parts = [ch.choices[0].delta.content or "" for ch in c.chat.completions.create(
            model=m, messages=MSG, max_tokens=30, stream=True) if ch.choices]
        return len(parts) > 3, f"{len(parts)} chunks"

    def stream_usage():
        usage = None
        for ch in c.chat.completions.create(model=m, messages=MSG, max_tokens=20, stream=True,
                                            stream_options={"include_usage": True}):
            if ch.usage:
                usage = ch.usage
        return usage is not None, f"usage={usage.total_tokens if usage else None}"

    def tools():
        r = c.chat.completions.create(model=m, tools=TOOLS, messages=[{"role": "user",
              "content": "What is the bitrate of stream cam-17 right now?"}], max_tokens=200)
        tc = r.choices[0].message.tool_calls
        if not tc:
            return False, f"no tool_calls, text={str(r.choices[0].message.content)[:60]!r}"
        args = json.loads(tc[0].function.arguments)
        return tc[0].function.name == "get_stream_bitrate" and args.get("stream_id") == "cam-17", f"{tc[0].function.name}({args})"

    def tool_choice_required():
        r = c.chat.completions.create(model=m, tools=TOOLS, tool_choice="required",
              messages=[{"role": "user", "content": "Hello there."}], max_tokens=200)
        tc = r.choices[0].message.tool_calls
        return bool(tc), f"tool_calls={len(tc) if tc else 0}"

    def json_schema():
        r = c.chat.completions.create(model=m, messages=MSG, max_tokens=120,
              response_format={"type": "json_schema", "json_schema": SCHEMA})
        d = json.loads(r.choices[0].message.content)
        ok = set(d) == {"height", "bitrate_kbps", "codec"} and d["codec"] in ("h264", "hevc", "av1") and isinstance(d["height"], int)
        return ok, json.dumps(d)

    def json_object():
        r = c.chat.completions.create(model=m, max_tokens=120, response_format={"type": "json_object"},
              messages=[{"role": "user", "content": MSG[0]["content"] + " Answer in JSON."}])
        json.loads(r.choices[0].message.content)
        return True, r.choices[0].message.content[:80]

    def logprobs():
        r = c.chat.completions.create(model=m, messages=MSG, max_tokens=5, logprobs=True, top_logprobs=2)
        lp = r.choices[0].logprobs
        return bool(lp and lp.content), f"tokens with logprobs={len(lp.content) if lp and lp.content else 0}"

    def n2():
        r = c.chat.completions.create(model=m, messages=MSG, max_tokens=10, n=2, temperature=1)
        return len(r.choices) == 2, f"choices={len(r.choices)}"

    def seed():
        outs = [c.chat.completions.create(model=m, messages=MSG, max_tokens=20, temperature=0.9, seed=42)
                .choices[0].message.content for _ in range(2)]
        return outs[0] == outs[1], "identical" if outs[0] == outs[1] else "differ"

    def models():
        ids = [x.id for x in c.models.list().data]
        return len(ids) > 0, f"{ids[:3]}"

    def embeddings():
        r = c.embeddings.create(model=m, input="RTSP camera reconnect")
        return len(r.data[0].embedding) > 0, f"dim={len(r.data[0].embedding)}"

    def responses_api():
        r = c.responses.create(model=m, input="Say OK.", max_output_tokens=16)
        return bool(r.output_text), f"output_text={r.output_text!r}"

    for name, fn in [("chat.completions basic", basic), ("max_completion_tokens", max_completion_tokens),
                     ("streaming", stream), ("stream_options.include_usage", stream_usage),
                     ("tools (function calling)", tools), ("tool_choice=required", tool_choice_required),
                     ("response_format json_schema strict", json_schema), ("response_format json_object", json_object),
                     ("logprobs + top_logprobs", logprobs), ("n=2", n2), ("seed reproducibility", seed),
                     ("models.list", models), ("embeddings", embeddings), ("Responses API", responses_api)]:
        run(name, fn, R)
    json.dump({"base_url": a.base_url, "model": m, "date": time.strftime("%Y-%m-%d"), "results": R},
              open(a.out, "w"), indent=1)
    print(f"{sum(r['status']=='PASS' for r in R)}/{len(R)} PASS")


if __name__ == "__main__":
    main()
