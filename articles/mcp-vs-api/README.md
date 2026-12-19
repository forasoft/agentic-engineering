# MCP vs API: one media tool, built three ways

Code and raw results for the article **[MCP vs API: When AI Agents Need MCP (We Measured It)](https://www.forasoft.com/blog/article/mcp-vs-api)** on forasoft.com.

**Checked:** 2026-12-19 · MCP spec 2026-07-28 · MCP Python SDK 2.3.0 · Python 3.13 · ffprobe 6.1 · Node 22 · Linux x86_64.

## What's here

| File | What it is |
|---|---|
| `media_api.py` | The "existing API": a 55-line stdlib REST service around `ffprobe`, read-only, scoped to `samples/`, refuses `../` |
| `direct_tool.py` | Option A: hand-written tool schema (Anthropic format) + dispatcher that calls the REST API |
| `mcp_server.py` | Option B: the same capability as an MCP server (stdio or Streamable HTTP) |
| `bench.py` | Measures lines of code, definition and result tokens, latency (500 calls), cold start, bad-input handling |
| `catalog.py` | Lists tools of public MCP servers over stdio (no credentials) and counts definition tokens |
| `list_github_tools.py` | Same for GitHub's official Go server (v2.4.1), stdlib only |
| `make_samples.sh` | Generates the four synthetic test files with ffmpeg |
| `results/bench.json`, `results/catalog.json` | Raw results from 2026-12-19 |

Option C (CLI) is the agent running `ffprobe -show_format -show_streams` through its own shell; `bench.py` measures it directly.

## Run

```bash
pip install -r requirements.txt          # plus ffmpeg/ffprobe on PATH
./make_samples.sh
python media_api.py 8710 &               # REST API
python mcp_server.py http 8720 &         # MCP over Streamable HTTP (bench.py also spawns a stdio copy)
N=500 python bench.py                    # -> results/bench.json

# context cost of public servers (npm packages in ../npm/node_modules, see catalog.py)
npm i @modelcontextprotocol/server-filesystem @modelcontextprotocol/server-memory \
  @modelcontextprotocol/server-everything @playwright/mcp @modelcontextprotocol/server-github \
  @notionhq/notion-mcp-server @upstash/context7-mcp figma-developer-mcp
NPM_DIR=./node_modules python catalog.py  # -> results/catalog.json
```

## Headline numbers (2026-12-19)

- Definition tokens: direct tool 94, MCP 113 (o200k_base proxy; Claude's tokenizer differs).
- Result for one 1080p file: direct 128, MCP text 155 (221 with the `structuredContent` copy), raw ffprobe JSON 1,155.
- Median latency over 500 calls: direct 37.9 ms, MCP stdio 40.1 ms, MCP HTTP 39.9 ms; stdio cold start 726 ms median.
- Tool definitions of public servers: GitHub official 6,474 (read-only) / 11,500 (default) / 24,968 (all toolsets); Notion 17,161; Playwright 4,071.

## Limits

One machine, no network latency. Token counts are a proxy. Model tool-selection accuracy was not measured (needs paid model runs). Sentry's server needs a login before it lists tools, so it isn't in the catalogue. Server tool lists change with every release; rerun before you rely on the numbers.

License: MIT (see repository root).
