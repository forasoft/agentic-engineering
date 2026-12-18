"""Shared code for FS-Bench: HTTP calls to local model servers, memory sampling on macOS,
code extraction and tool-call scoring. Standard library only (runs on the macOS system Python)."""
import json
import os
import platform
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "0.1.0"


# ---------------------------------------------------------------- HTTP

def http_json(url, payload=None, timeout=900, method=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def http_stream(url, payload, timeout=900):
    """Yield parsed SSE 'data:' JSON chunks from an OpenAI-compatible streaming endpoint."""
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            body = line[5:].strip()
            if body == "[DONE]":
                return
            try:
                yield json.loads(body)
            except ValueError:
                continue


# ---------------------------------------------------------------- memory (macOS)

def _vm_used_bytes():
    """System memory in use on macOS: active + wired + compressed pages. None elsewhere."""
    if platform.system() != "Darwin":
        return None
    try:
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    m = re.search(r"page size of (\d+) bytes", out)
    page = int(m.group(1)) if m else 16384
    vals = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip().rstrip(".")
            if v.isdigit():
                vals[k.strip()] = int(v)
    used = vals.get("Pages active", 0) + vals.get("Pages wired down", 0) + vals.get("Pages occupied by compressor", 0)
    return used * page


class MemSampler:
    """Samples system memory in a background thread; .peak_gb after stop()."""

    def __init__(self, interval=0.5):
        self.interval = interval
        self.peak = None
        self._stop = threading.Event()
        self._t = None

    def __enter__(self):
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()
        return self

    def _run(self):
        while not self._stop.is_set():
            v = _vm_used_bytes()
            if v is not None:
                self.peak = v if self.peak is None else max(self.peak, v)
            self._stop.wait(self.interval)

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(timeout=5)

    @property
    def peak_gb(self):
        return None if self.peak is None else round(self.peak / 2 ** 30, 2)


# ---------------------------------------------------------------- environment

def _cmd(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def environment(base_url, backend):
    env = {
        "fs_bench_version": VERSION,
        "date_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "os": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "backend": backend,
        "base_url": base_url,
    }
    if platform.system() == "Darwin":
        env["cpu"] = _cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
        mem = _cmd(["sysctl", "-n", "hw.memsize"])
        env["memory_gb"] = round(int(mem) / 2 ** 30) if mem and mem.isdigit() else None
        env["macos"] = _cmd(["sw_vers", "-productVersion"])
        env["idle_used_gb"] = round((_vm_used_bytes() or 0) / 2 ** 30, 2)
    if backend == "ollama":
        try:
            env["ollama_version"] = http_json(base_url + "/api/version", timeout=10).get("version")
        except Exception:
            env["ollama_version"] = None
    return env


# ---------------------------------------------------------------- model servers

def list_ollama_models(base_url):
    tags = http_json(base_url + "/api/tags", timeout=30)
    return [m["name"] for m in tags.get("models", [])]


def ollama_loaded_size_gb(base_url, model):
    try:
        ps = http_json(base_url + "/api/ps", timeout=10)
    except Exception:
        return None
    for m in ps.get("models", []):
        if m.get("name") == model or m.get("model") == model:
            return round(m.get("size", 0) / 2 ** 30, 2)
    return None


def ollama_unload(base_url, model):
    try:
        http_json(base_url + "/api/generate", {"model": model, "keep_alive": 0}, timeout=120)
    except Exception:
        pass


def chat_ollama(base_url, model, messages, temperature, seed, num_ctx, timeout, num_predict=None):
    opts = {"temperature": temperature, "seed": seed, "num_ctx": num_ctx}
    if num_predict:
        opts["num_predict"] = num_predict
    t0 = time.time()
    r = http_json(base_url + "/api/chat", {"model": model, "messages": messages, "stream": False,
                                           "options": opts, "keep_alive": "15m"}, timeout=timeout)
    wall = time.time() - t0
    ns = 1e9
    pe, pd = r.get("prompt_eval_count") or 0, (r.get("prompt_eval_duration") or 0) / ns
    ec, ed = r.get("eval_count") or 0, (r.get("eval_duration") or 0) / ns
    msg = r.get("message", {})
    return {
        "content": msg.get("content") or "",
        "thinking_chars": len(msg.get("thinking") or ""),
        "prompt_tokens": pe, "completion_tokens": ec,
        "prompt_tps": round(pe / pd, 1) if pd else None,
        "gen_tps": round(ec / ed, 1) if ed else None,
        "load_s": round((r.get("load_duration") or 0) / ns, 2),
        "wall_s": round(wall, 2),
        "ttft_s": None,
        "tokens_exact": True,
    }


def chat_openai(base_url, model, messages, temperature, seed, timeout, max_tokens=None):
    payload = {"model": model, "messages": messages, "temperature": temperature, "seed": seed,
               "stream": True, "stream_options": {"include_usage": True}}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    t0 = time.time()
    first = None
    parts = []
    usage = None
    for ch in http_stream(base_url + "/v1/chat/completions", payload, timeout=timeout):
        if ch.get("usage"):
            usage = ch["usage"]
        for c in ch.get("choices") or []:
            delta = c.get("delta") or {}
            piece = (delta.get("content") or "") + (delta.get("reasoning_content") or "")
            if piece:
                if first is None:
                    first = time.time()
                parts.append(delta.get("content") or "")
    end = time.time()
    content = "".join(parts)
    exact = bool(usage)
    pt = (usage or {}).get("prompt_tokens") or 0
    ct = (usage or {}).get("completion_tokens") or max(1, len(content) // 4)
    ttft = (first - t0) if first else None
    gen_time = (end - first) if first else None
    return {
        "content": content, "thinking_chars": 0,
        "prompt_tokens": pt, "completion_tokens": ct,
        "prompt_tps": round(pt / ttft, 1) if (pt and ttft) else None,
        "gen_tps": round(ct / gen_time, 1) if gen_time else None,
        "load_s": None, "wall_s": round(end - t0, 2),
        "ttft_s": round(ttft, 2) if ttft else None,
        "tokens_exact": exact,
    }


def chat_tools(openai_base, model, messages, tools, temperature, seed, timeout):
    """Non-streaming OpenAI-compatible call with tools. Returns (tool_calls, content, wall_s)."""
    t0 = time.time()
    r = http_json(openai_base + "/v1/chat/completions",
                  {"model": model, "messages": messages, "tools": tools, "temperature": temperature,
                   "seed": seed, "stream": False}, timeout=timeout)
    msg = (r.get("choices") or [{}])[0].get("message") or {}
    return msg.get("tool_calls") or [], msg.get("content") or "", round(time.time() - t0, 2)


# ---------------------------------------------------------------- code extraction

THINK_RE = re.compile(r"<think>.*?</think>", re.S | re.I)
BLOCK_RE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.S | re.I)


def extract_code(text, entrypoint):
    text = THINK_RE.sub("", text or "")
    blocks = BLOCK_RE.findall(text)
    for b in blocks:
        if re.search(r"^\s*def\s+%s\s*\(" % re.escape(entrypoint), b, re.M):
            return b
    if blocks:
        return max(blocks, key=len)
    return text


def run_checker(task_dir, code, timeout=60):
    """Write code to a temp file and run the task checker. Returns (passed, reason)."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        sol = os.path.join(d, "solution.py")
        with open(sol, "w") as f:
            f.write(code)
        try:
            p = subprocess.run([sys_executable(), os.path.join(task_dir, "check.py"), sol],
                               capture_output=True, text=True, timeout=timeout, cwd=d)
        except subprocess.TimeoutExpired:
            return False, "timeout after %ss" % timeout
        out_lines = (p.stdout or "").strip().splitlines()
        err_lines = (p.stderr or "").strip().splitlines()
        last = out_lines[-1] if out_lines else (err_lines[-1] if err_lines else "no output")
        return p.returncode == 0 and last == "PASS", last[:300]


def sys_executable():
    import sys
    return sys.executable or "python3"


# ---------------------------------------------------------------- tool-call scoring

def _schema_ok(args, schema):
    props = schema.get("properties", {})
    for k in schema.get("required", []):
        if k not in args:
            return "missing required arg %r" % k
    if schema.get("additionalProperties") is False:
        extra = set(args) - set(props)
        if extra:
            return "unknown args %r" % sorted(extra)
    for k, v in args.items():
        p = props.get(k, {})
        t = p.get("type")
        if t == "integer" and not (isinstance(v, int) and not isinstance(v, bool)):
            return "arg %r must be an integer, got %r" % (k, v)
        if t == "string" and not isinstance(v, str):
            return "arg %r must be a string, got %r" % (k, v)
        if "enum" in p and v not in p["enum"]:
            return "arg %r=%r not in enum" % (k, v)
        if "minimum" in p and isinstance(v, (int, float)) and v < p["minimum"]:
            return "arg %r below minimum" % k
        if "maximum" in p and isinstance(v, (int, float)) and v > p["maximum"]:
            return "arg %r above maximum" % k
    return None


def score_tool_call(tool_calls, expect, tools):
    """Return (passed, reason). Exactly one correct call is required when a tool is expected."""
    want = expect.get("tool")
    if want is None:
        return (not tool_calls), ("ok" if not tool_calls else "called a tool when none was needed")
    if not tool_calls:
        return False, "no tool call"
    call = tool_calls[0].get("function") or {}
    name = call.get("name")
    if name != want:
        return False, "called %r, expected %r" % (name, want)
    raw = call.get("arguments")
    if isinstance(raw, dict):
        args = raw
    else:
        try:
            args = json.loads(raw or "{}")
        except ValueError:
            return False, "arguments are not valid JSON"
    if not isinstance(args, dict):
        return False, "arguments are not an object"
    schema = next(t["function"]["parameters"] for t in tools if t["function"]["name"] == want)
    err = _schema_ok(args, schema)
    if err:
        return False, err
    for k, rule in expect.get("args", {}).items():
        v = args.get(k)
        if "eq" in rule and v != rule["eq"]:
            return False, "arg %r=%r, expected %r" % (k, v, rule["eq"])
        if "contains_any" in rule and not any(s.lower() in str(v).lower() for s in rule["contains_any"]):
            return False, "arg %r=%r should mention one of %r" % (k, v, rule["contains_any"])
    if len(tool_calls) > 1:
        return False, "made %d tool calls, expected 1" % len(tool_calls)
    return True, "ok"
