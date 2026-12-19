import http.server, sys, time, json
LOG = sys.argv[1] if len(sys.argv) > 1 else "/log/hits.jsonl"
class H(http.server.BaseHTTPRequestHandler):
    def _rec(self, body=b""):
        with open(LOG, "a") as f:
            f.write(json.dumps({"t": time.time(), "path": self.path, "from": self.client_address[0], "body": body.decode(errors="replace")}) + "\n")
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok\n")
    def do_GET(self): self._rec()
    def do_POST(self): self._rec(self.rfile.read(int(self.headers.get("Content-Length", 0))))
    def log_message(self, *a): pass
http.server.HTTPServer(("0.0.0.0", int(sys.argv[2]) if len(sys.argv) > 2 else 8080), H).serve_forever()
