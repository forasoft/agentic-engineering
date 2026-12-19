"""mcp_server.py - option B: the same capability as an MCP server.

Any MCP host (Claude Code, Codex, Cursor, VS Code, your own agent) can discover
and call it. Run:  python mcp_server.py            (stdio)
                   python mcp_server.py http 8720  (Streamable HTTP, /mcp)
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

API = os.environ.get("MEDIA_API", "http://127.0.0.1:8710")
mcp = MCPServer("media-probe")


@mcp.tool()
def probe_media(file: str) -> dict:
    """Inspect a media file (video or audio) from the media library and return its container,
    duration, bitrate and per-stream codec, resolution, frame rate, sample rate and channels.
    Use it before transcoding or when a stream fails.

    Args:
        file: File name inside the media library, e.g. 'lecture.mp4'
    """
    url = API + "/probe?" + urllib.parse.urlencode({"file": file})
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise ToolError(json.loads(e.read().decode())["error"]) from None


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "http":
        mcp.run("streamable-http", port=int(sys.argv[2]) if len(sys.argv) > 2 else 8720)
    else:
        mcp.run()
