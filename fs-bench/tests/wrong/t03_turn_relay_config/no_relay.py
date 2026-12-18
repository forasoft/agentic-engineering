def make_rtc_config(host, username, credential):
    return {"iceServers": [{"urls": ["stun:%s:3478" % host, "turn:%s:3478" % host, "turn:%s:443?transport=tcp" % host],
                            "username": username, "credential": credential}]}
