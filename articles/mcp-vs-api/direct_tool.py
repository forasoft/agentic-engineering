"""direct_tool.py - option A: a hand-written tool for your own agent loop.

You paste TOOL into the `tools` array of the model API call and route the
model's tool call to call_tool(). Works with one host: the one you wrote.
"""
import json, os, urllib.error, urllib.parse, urllib.request

API = os.environ.get("MEDIA_API", "http://127.0.0.1:8710")

TOOL = {  # Anthropic Messages API format; OpenAI uses "parameters" instead of "input_schema"
    "name": "probe_media",
    "description": "Inspect a media file (video or audio) from the media library and return its "
                   "container, duration, bitrate and per-stream codec, resolution, frame rate, "
                   "sample rate and channels. Use it before transcoding or when a stream fails.",
    "input_schema": {
        "type": "object",
        "properties": {"file": {"type": "string", "description": "File name inside the media library, e.g. 'lecture.mp4'"}},
        "required": ["file"],
    },
}


def call_tool(name: str, args: dict) -> dict:
    if name != "probe_media":
        return {"is_error": True, "content": f"unknown tool {name}"}
    if not isinstance(args.get("file"), str):            # validation is on you
        return {"is_error": True, "content": "argument 'file' must be a string"}
    url = API + "/probe?" + urllib.parse.urlencode({"file": args["file"]})
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return {"is_error": False, "content": r.read().decode()}
    except urllib.error.HTTPError as e:
        return {"is_error": True, "content": e.read().decode()}
