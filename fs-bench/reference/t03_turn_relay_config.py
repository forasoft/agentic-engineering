def make_rtc_config(host, username, credential):
    return {
        "iceServers": [{
            "urls": ["turns:%s:443?transport=tcp" % host, "turn:%s:3478?transport=udp" % host],
            "username": username,
            "credential": credential,
        }],
        "iceTransportPolicy": "relay",
    }
