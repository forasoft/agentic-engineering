"""catalog.py - how many tokens do popular MCP servers put into context before any work?

Connects to each server over stdio, lists tools, and counts tokens of
{name, description, inputSchema} per tool (what a host forwards to the model).
Token counts: tiktoken o200k_base, a proxy. Writes results/catalog.json.
"""
import asyncio, json, os, sys, time
import tiktoken
from mcp import Client, StdioServerParameters

ENC = tiktoken.get_encoding("o200k_base")
NPM = os.environ.get("NPM_DIR", "../npm/node_modules")
DUMMY = {"GITHUB_PERSONAL_ACCESS_TOKEN": "dummy", "FIGMA_API_KEY": "dummy", "SENTRY_ACCESS_TOKEN": "dummy",
         "NOTION_TOKEN": "dummy", "PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/tmp")}
SERVERS = {  # label: (command, args)
    "filesystem (reference)": ("node", [f"{NPM}/@modelcontextprotocol/server-filesystem/dist/index.js", "/tmp"]),
    "memory (reference)": ("node", [f"{NPM}/@modelcontextprotocol/server-memory/dist/index.js"]),
    "everything (reference test server)": ("node", [f"{NPM}/@modelcontextprotocol/server-everything/dist/index.js"]),
    "Playwright MCP": ("node", [f"{NPM}/@playwright/mcp/cli.js"]),
    "GitHub (archived npm server)": ("node", [f"{NPM}/@modelcontextprotocol/server-github/dist/index.js"]),
    "Notion": ("node", [f"{NPM}/@notionhq/notion-mcp-server/bin/cli.mjs"]),
    "Context7 (docs)": ("node", [f"{NPM}/@upstash/context7-mcp/dist/index.js"]),
    "Figma (Framelink)": ("node", [f"{NPM}/figma-developer-mcp/dist/bin.js", "--stdio"]),
    "Sentry": ("node", [f"{NPM}/@sentry/mcp-server/dist/index.js"]),
    "media-probe (ours)": (sys.executable, ["mcp_server.py"]),
}
for extra in sys.argv[1:]:  # label=command arg arg ...
    label, cmd = extra.split("=", 1); parts = cmd.split()
    SERVERS[label] = (parts[0], parts[1:])


async def one(label, cmd, args):
    async with Client(StdioServerParameters(command=cmd, args=args, env=DUMMY), read_timeout_seconds=60) as c:
        tools = (await c.list_tools()).tools
        per = [len(ENC.encode(json.dumps({"name": t.name, "description": t.description or "",
                                         "input_schema": t.input_schema}, separators=(",", ":")))) for t in tools]
        return {"server": label, "tools": len(tools), "tokens": sum(per),
                "max_tool_tokens": max(per) if per else 0, "protocol": c.protocol_version}


async def main():
    out = []
    for label, (cmd, args) in SERVERS.items():
        try:
            r = await asyncio.wait_for(one(label, cmd, args), 90)
        except Exception as e:  # noqa: BLE001
            r = {"server": label, "error": repr(e)[:160]}
        print(json.dumps(r)); out.append(r)
    os.makedirs("results", exist_ok=True)
    json.dump({"date": time.strftime("%Y-%m-%d"), "tokenizer": "o200k_base", "servers": out},
              open("results/catalog.json", "w"), indent=2)

asyncio.run(main())
