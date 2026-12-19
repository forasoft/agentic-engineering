WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TOPIC = "tns1:RuleEngine/CellMotionDetector/Motion"


def _msg(src_items, data_items, topic=TOPIC, utc="2024-05-01T10:20:30Z",
         p="wsnt", t="tt", extra_ns=""):
    src = "".join(f'<{t}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in src_items)
    dat = "".join(f'<{t}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data_items)
    return (
        f'<{p}:NotificationMessage xmlns:{p}="{WSNT}" xmlns:{t}="{TT}" '
        f'xmlns:tns1="http://www.onvif.org/ver10/topics"{extra_ns}>'
        f'<{p}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">{topic}</{p}:Topic>'
        f'<{p}:Message><{t}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f'<{t}:Source>{src}</{t}:Source><{t}:Data>{dat}</{t}:Data>'
        f'</{t}:Message></{p}:Message></{p}:NotificationMessage>'
    )


def _check(f, xml, exp, label):
    got = f(xml)
    if not isinstance(got, dict):
        raise AssertionError(f"{label}: result is not a dict")
    for k, v in exp.items():
        if got.get(k) != v:
            raise AssertionError(f"{label}: {k} expected {v!r} got {got.get(k)!r}")
    if got.get("is_motion") is not exp["is_motion"]:
        raise AssertionError(f"{label}: is_motion must be a real bool")


def run(f):
    src1 = [("VideoSourceConfigurationToken", "VSC1"), ("VideoAnalyticsConfigurationToken", "VAC1"), ("Rule", "MyMotionDetectorRule")]
    _check(f, _msg(src1, [("IsMotion", "true")]),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": dict(src1), "is_motion": True}, "basic true")

    _check(f, _msg([("Rule", "R")], [("IsMotion", "false")], utc="2023-12-31T23:59:59.500Z"),
           {"topic": TOPIC, "utc_time": "2023-12-31T23:59:59.500Z",
            "source": {"Rule": "R"}, "is_motion": False}, "basic false")

    _check(f, _msg([("Source", "cam2")], [("State", "true")], p="n1", t="x"),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Source": "cam2"}, "is_motion": True}, "different prefixes + State")

    _check(f, _msg([("Rule", "R")], [("State", "1")], p="a", t="b"),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Rule": "R"}, "is_motion": True}, "State=1")

    _check(f, _msg([("Rule", "R")], [("IsMotion", "0")]),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Rule": "R"}, "is_motion": False}, "IsMotion=0")

    _check(f, _msg([("Rule", "R")], [("IsMotion", "yes")]),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Rule": "R"}, "is_motion": False}, "non-true value is False")

    _check(f, _msg([("Rule", "R")], [("Other", "true"), ("IsMotion", "true")]),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Rule": "R"}, "is_motion": True}, "other data item ignored")

    _check(f, _msg([("Rule", "R")], [("Other", "true"), ("Foo", "1")]),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Rule": "R"}, "is_motion": False}, "no motion item -> False")

    _check(f, _msg([("Rule", "R")], [("IsMotion", "true")], topic="\n   tns1:VideoSource/MotionAlarm \t\n"),
           {"topic": "tns1:VideoSource/MotionAlarm", "utc_time": "2024-05-01T10:20:30Z",
            "source": {"Rule": "R"}, "is_motion": True}, "topic stripped")

    inner = _msg([("Rule", "R"), ("Channel", "3")], [("IsMotion", "true")], p="wsnt", t="tt")
    env = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
           '<s:Header/><s:Body>'
           f'<wsnt:Notify xmlns:wsnt="{WSNT}">{inner}</wsnt:Notify>'
           '</s:Body></s:Envelope>')
    _check(f, env, {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
                    "source": {"Rule": "R", "Channel": "3"}, "is_motion": True},
           "SOAP envelope")

    # Source items must not include Data items
    _check(f, _msg([("A", "1")], [("IsMotion", "true"), ("B", "2")]),
           {"topic": TOPIC, "utc_time": "2024-05-01T10:20:30Z",
            "source": {"A": "1"}, "is_motion": True}, "source excludes data items")
