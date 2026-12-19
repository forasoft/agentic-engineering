"""list_github_tools.py - dump the tool list of GitHub's official MCP server (Go binary) without credentials.

Usage: python list_github_tools.py out.json [server flags, e.g. --toolsets all | --read-only]
Needs ./github-mcp-server from https://github.com/github/github-mcp-server/releases (we used v2.4.1).
Uses the legacy initialize handshake over stdio, stdlib only. Count tokens with catalog.py's method.
"""
import json, os, subprocess, sys

p = subprocess.Popen(["./github-mcp-server", "stdio"] + sys.argv[2:], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.DEVNULL, text=True, env={**os.environ, "GITHUB_PERSONAL_ACCESS_TOKEN": "dummy"})


def send(m):
    p.stdin.write(json.dumps(m) + "\n"); p.stdin.flush()


def recv(i):
    while True:
        m = json.loads(p.stdout.readline())
        if m.get("id") == i:
            return m


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "catalog", "version": "1"}}})
init = recv(1)
send({"jsonrpc": "2.0", "method": "notifications/initialized"})
tools, cur = [], None
while True:
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": ({"cursor": cur} if cur else {})})
    r = recv(2)["result"]; tools += r["tools"]; cur = r.get("nextCursor")
    if not cur:
        break
json.dump({"protocol": init["result"]["protocolVersion"], "server": init["result"]["serverInfo"], "tools": tools},
          open(sys.argv[1], "w"))
print(len(tools), "tools,", init["result"]["protocolVersion"])
p.kill()
