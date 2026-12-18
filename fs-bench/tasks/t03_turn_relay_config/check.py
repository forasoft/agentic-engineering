import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close
import json


def cases(f):
    cfg = f("turn.example.com", "alice", "s3cret")
    json.dumps(cfg)  # must be JSON-serialisable
    eq(cfg.get("iceTransportPolicy"), "relay", "iceTransportPolicy")
    servers = cfg.get("iceServers")
    assert isinstance(servers, list) and servers, "iceServers must be a non-empty list"
    urls = []
    tls_ok = False
    for s in servers:
        u = s.get("urls")
        u = [u] if isinstance(u, str) else list(u or [])
        urls += u
        for x in u:
            if x.startswith("turns:turn.example.com:443") and "transport=udp" not in x:
                assert s.get("username") == "alice" and s.get("credential") == "s3cret", \
                    "TLS TURN entry must carry username and credential"
                tls_ok = True
    assert tls_ok, "need a turns: URL on turn.example.com:443 (TLS over TCP); got %r" % urls
    assert any(x.startswith("turn:turn.example.com:3478") and "transport=tcp" not in x for x in urls), \
        "need a UDP turn: URL on port 3478; got %r" % urls


main("make_rtc_config", cases)
