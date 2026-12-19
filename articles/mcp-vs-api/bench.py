"""bench.py - measure the same integration three ways: direct tool, MCP (stdio, HTTP), CLI.

Needs: media_api.py on :8710, `python mcp_server.py http 8720` running, samples/ made by make_samples.sh.
Writes results/bench.json. Token counts use tiktoken o200k_base as a proxy (Claude's tokenizer differs).
"""
import asyncio, io, json, os, statistics, subprocess, sys, time, tokenize
import tiktoken
from mcp import Client, StdioServerParameters
import direct_tool

N = int(os.environ.get("N", 500))
ENC = tiktoken.get_encoding("o200k_base")
tok = lambda o: len(ENC.encode(o if isinstance(o, str) else json.dumps(o, separators=(",", ":"))))
FILES_OK = ["lecture_1080p.mp4", "clip_720p.webm", "voice.m4a"]
FILES_BAD = ["broken.mp4", "missing.mp4", "../../etc/passwd"]


def sloc(path):
    toks = tokenize.generate_tokens(io.StringIO(open(path).read()).readline)
    lines = set()
    for t in toks:
        if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                          tokenize.DEDENT, tokenize.ENDMARKER, tokenize.STRING):
            lines.add(t.start[0])
    return len(lines)


def pct(xs, p):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(len(xs) * p))]


def summary(ms):
    return {"n": len(ms), "p50_ms": round(statistics.median(ms), 2), "p95_ms": round(pct(ms, 0.95), 2),
            "mean_ms": round(statistics.mean(ms), 2)}


async def mcp_calls(client, n):
    lat, errs, flagged = [], 0, 0
    for i in range(n):
        f = (FILES_OK + FILES_BAD)[i % 6]
        t = time.perf_counter()
        try:
            r = await client.call_tool("probe_media", {"file": f})
            if r.is_error: flagged += 1
        except Exception:  # protocol-level failure
            errs += 1
        lat.append((time.perf_counter() - t) * 1000)
    return lat, errs, flagged


async def main():
    res = {"date": time.strftime("%Y-%m-%d"), "n_calls": N, "python": sys.version.split()[0]}
    import importlib.metadata as md
    res["mcp_sdk"] = md.version("mcp")
    res["ffprobe"] = subprocess.run(["ffprobe", "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    res["sloc"] = {f: sloc(f) for f in ["media_api.py", "direct_tool.py", "mcp_server.py"]}

    # 1. definition tokens
    stdio = StdioServerParameters(command=sys.executable, args=["mcp_server.py"])
    async with Client(stdio) as c:
        tools = (await c.list_tools()).tools
        res["protocol_version"] = c.protocol_version
        t = tools[0].model_dump(exclude_none=True, by_alias=True)
        res["definition_tokens"] = {
            "direct_tool": tok(direct_tool.TOOL),
            "mcp_tool_as_forwarded": tok({k: t[k] for k in ("name", "description", "inputSchema")}),
            "mcp_tool_full_listing": tok(t),
        }
        r = await c.call_tool("probe_media", {"file": "lecture_1080p.mp4"})
        mcp_result = r.model_dump(exclude_none=True, by_alias=True)

    # 2. result tokens for one 1080p file
    raw = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                          "samples/lecture_1080p.mp4"], capture_output=True, text=True).stdout
    direct_res = direct_tool.call_tool("probe_media", {"file": "lecture_1080p.mp4"})["content"]
    res["result_tokens"] = {"cli_raw_ffprobe_json": tok(raw), "direct_tool": tok(direct_res),
                            "mcp_text_content_only": tok(mcp_result["content"][0]["text"]),
                            "mcp_full_result_text_plus_structured": tok(mcp_result)}

    # 3. latency + reliability, warm connections
    lat, errs, flagged = [], 0, 0
    for i in range(N):
        f = (FILES_OK + FILES_BAD)[i % 6]
        t0 = time.perf_counter()
        try:
            if direct_tool.call_tool("probe_media", {"file": f})["is_error"]: flagged += 1
        except Exception:
            errs += 1
        lat.append((time.perf_counter() - t0) * 1000)
    res["direct_http"] = summary(lat) | {"transport_errors": errs, "tool_errors_flagged": flagged}

    async with Client(stdio) as c:
        lat, errs, flagged = await mcp_calls(c, N)
    res["mcp_stdio"] = summary(lat) | {"transport_errors": errs, "tool_errors_flagged": flagged}
    async with Client("http://127.0.0.1:8720/mcp") as c:
        lat, errs, flagged = await mcp_calls(c, N)
    res["mcp_streamable_http"] = summary(lat) | {"transport_errors": errs, "tool_errors_flagged": flagged}

    lat = []
    for i in range(N):
        f = "samples/" + FILES_OK[i % 3]
        t0 = time.perf_counter()
        subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", f],
                       capture_output=True)
        lat.append((time.perf_counter() - t0) * 1000)
    res["cli_ffprobe_only_ok_files"] = summary(lat)

    # 4. cold start: spawn stdio server, connect, first call
    cold = []
    for _ in range(20):
        t0 = time.perf_counter()
        async with Client(stdio) as c:
            await c.call_tool("probe_media", {"file": "voice.m4a"})
        cold.append((time.perf_counter() - t0) * 1000)
    res["mcp_stdio_cold_start"] = summary(cold)

    # 5. bad arguments: who validates?
    async with Client(stdio) as c:
        r = await c.call_tool("probe_media", {"file": 42})
    res["bad_argument"] = {"mcp": "rejected by SDK schema validation, isError=%s" % r.is_error,
                           "direct": direct_tool.call_tool("probe_media", {"file": 42})["content"]}
    os.makedirs("results", exist_ok=True)
    json.dump(res, open("results/bench.json", "w"), indent=2)
    print(json.dumps(res, indent=2))

asyncio.run(main())
