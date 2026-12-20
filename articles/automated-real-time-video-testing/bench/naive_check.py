#!/usr/bin/env python3
"""The "button works" baseline: what a typical E2E/smoke check asserts about media.
Streams present, duration within 1 s of expected, decoder reports no errors."""
import subprocess, sys, json
cap = sys.argv[1]
s = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json", cap], capture_output=True, text=True).stdout)
types = {x["codec_type"] for x in s.get("streams", [])}
dur = float(s.get("format", {}).get("duration", 0) or 0)
err = subprocess.run(["ffmpeg", "-v", "error", "-i", cap, "-f", "null", "-"], capture_output=True, text=True).stderr.strip()
ok = {"video_present": "video" in types, "audio_present": "audio" in types, "duration_ok": abs(dur - 40) <= 1.0, "decodes_clean": err == ""}
print(json.dumps({"pass": all(ok.values()), "checks": ok, "duration": dur}))
sys.exit(0 if all(ok.values()) else 1)
