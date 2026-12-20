# Spec: module `sdp_codecs.py`

Import it in tests as `from sdp_codecs import parse_sdp_codecs`.

Function `parse_sdp_codecs(sdp: str) -> list` that parses a WebRTC SDP and returns one dict per m-line, in order:

{"media": str, "port": int, "codecs": [ ... ]}

Each codec is {"pt": int, "name": str, "clock": int, "channels": int or None}, listed in the order the payload types appear on the m-line.

Rules:
- Name, clock rate and channels come from the matching `a=rtpmap:` line of that media section. `channels` is None when rtpmap has no channel count.
- A static payload type with no rtpmap line uses the RFC 3551 table. You must support 0 = PCMU/8000, 8 = PCMA/8000, 9 = G722/8000 (channels None).
- rtpmap lines belong to the media section they appear in (after its m-line).
- Lines may end with \r\n or \n.
