def _urls(cfg):
    out = []
    for s in cfg["iceServers"]:
        u = s["urls"]
        if isinstance(u, str):
            u = [u]
        out.extend((x, s) for x in u)
    return out


def _check(f, host, user, cred):
    cfg = f(host, user, cred)
    assert isinstance(cfg, dict), "result must be a dict"
    assert cfg.get("iceTransportPolicy") == "relay", "iceTransportPolicy must be 'relay'"
    assert isinstance(cfg.get("iceServers"), list) and cfg["iceServers"], "iceServers must be a non-empty list"
    pairs = _urls(cfg)
    for u, s in pairs:
        assert isinstance(u, str), "url must be string"
        assert not u.lower().startswith("stun"), "no STUN allowed with relay-only: " + u
        assert u.lower().startswith(("turn:", "turns:")), "non-TURN url: " + u
        assert s.get("username") == user, "username missing/wrong on server for " + u
        assert s.get("credential") == cred, "credential missing/wrong on server for " + u
        assert host in u, "host not used in " + u
    tls = [u for u, _ in pairs if u.lower().startswith("turns:")
           and (host + ":443") in u and "transport=udp" not in u]
    assert tls, "missing turns:%s:443 (TLS over TCP) url" % host
    for u in tls:
        rest = u.split("?", 1)
        assert len(rest) == 1 or "transport=tcp" in rest[1], "TLS url must be TCP: " + u
    udp = [u for u, _ in pairs if u.lower().startswith("turn:")
           and (host + ":3478") in u and "transport=tcp" not in u]
    assert udp, "missing turn:%s:3478 UDP url" % host
    return cfg


def run(f):
    # 1 basic
    _check(f, "turn.example.com", "alice", "s3cret")
    # 2 different values (no hardcoding)
    _check(f, "relay.corp.test", "bob", "pw-123")
    # 3 special characters passed through unchanged
    _check(f, "t.example.org", "user:1700000000", "a+b/c=d==")
    # 4 IP host
    _check(f, "203.0.113.7", "u", "c")
    # 5 exact key names at top level
    cfg = f("h.example.com", "u", "c")
    assert set(cfg.keys()) >= {"iceServers", "iceTransportPolicy"}, "missing top-level keys"
    assert "iceTransportPolicy" in cfg and cfg["iceTransportPolicy"] != "all", "policy must not be all"
    # 6 no port 80 / other-host leakage; no stun anywhere
    for u, _ in _urls(cfg):
        assert "stun" not in u.lower(), "stun url present"
    # 7 no shared mutable state across calls
    a = f("a.example.com", "ua", "ca")
    b = f("b.example.com", "ub", "cb")
    assert all("a.example.com" in u for u, _ in _urls(a)), "state leaked into first config"
    assert all("b.example.com" in u for u, _ in _urls(b)), "second config has wrong host"
    # 8 distinct URLs for 443 and 3478
    us = [u for u, _ in _urls(cfg)]
    assert len(set(us)) >= 2, "need at least two distinct urls"
