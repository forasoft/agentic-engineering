"""media_api.py - the "existing API": a tiny REST service that wraps ffprobe.

GET /probe?file=<name>  ->  JSON summary of one media file from MEDIA_DIR.
This is what both the direct tool and the MCP server call. Stdlib only.
"""
import json, os, subprocess, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

MEDIA_DIR = os.path.realpath(os.environ.get("MEDIA_DIR", "samples"))


def probe(name: str) -> dict:
    path = os.path.realpath(os.path.join(MEDIA_DIR, name))
    if not path.startswith(MEDIA_DIR + os.sep):          # least privilege: no ../ escapes
        raise PermissionError("file outside MEDIA_DIR")
    if not os.path.isfile(path):
        raise FileNotFoundError(name)
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        capture_output=True, text=True, timeout=20)
    if out.returncode != 0:
        raise ValueError("ffprobe failed: " + out.stderr.strip()[:200])
    raw = json.loads(out.stdout)
    fmt = raw.get("format", {})
    streams = []
    for s in raw.get("streams", []):
        item = {"type": s.get("codec_type"), "codec": s.get("codec_name")}
        if s.get("codec_type") == "video":
            item.update(width=s.get("width"), height=s.get("height"), fps=s.get("avg_frame_rate"),
                        pix_fmt=s.get("pix_fmt"))
        if s.get("codec_type") == "audio":
            item.update(sample_rate=s.get("sample_rate"), channels=s.get("channels"))
        streams.append(item)
    return {"file": name, "container": fmt.get("format_name"),
            "duration_s": round(float(fmt.get("duration", 0)), 3),
            "bitrate_kbps": round(int(fmt.get("bit_rate", 0)) / 1000), "streams": streams}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path != "/probe":
            return self._send(404, {"error": "not found"})
        name = (parse_qs(u.query).get("file") or [""])[0]
        try:
            self._send(200, probe(name))
        except PermissionError as e:
            self._send(403, {"error": str(e)})
        except FileNotFoundError as e:
            self._send(404, {"error": "no such file: " + str(e)})
        except Exception as e:  # noqa: BLE001
            self._send(422, {"error": str(e)})

    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8710
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
