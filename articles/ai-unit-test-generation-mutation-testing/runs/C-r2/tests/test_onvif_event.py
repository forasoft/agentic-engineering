import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
WSA = "http://www.w3.org/2005/08/addressing"
TT = "http://www.onvif.org/ver10/schema"
TOPIC = "tns1:RuleEngine/CellMotionDetector/Motion"


def msg(p_wsnt="wsnt", p_tt="tt", topic=f" {TOPIC} ", utc="2024-05-01T12:30:45.123Z",
        source=(("VideoSourceConfigurationToken", "vsc1"), ("Rule", "MyMotionDetectorRule")),
        data=(("IsMotion", "true"),), decl=True):
    ns = f' xmlns:{p_wsnt}="{WSNT}" xmlns:{p_tt}="{TT}"' if decl else ""
    src = "".join(f'<{p_tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source)
    dat = "".join(f'<{p_tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data)
    return (
        f"<{p_wsnt}:NotificationMessage{ns}>"
        f"<{p_wsnt}:Topic Dialect=\"http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet\">{topic}</{p_wsnt}:Topic>"
        f"<{p_wsnt}:Message>"
        f'<{p_tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f"<{p_tt}:Source>{src}</{p_tt}:Source>"
        f"<{p_tt}:Data>{dat}</{p_tt}:Data>"
        f"</{p_tt}:Message>"
        f"</{p_wsnt}:Message>"
        f"</{p_wsnt}:NotificationMessage>"
    )


def test_basic_motion_true():
    r = parse_motion_event(msg())
    assert r == {
        "topic": TOPIC,
        "utc_time": "2024-05-01T12:30:45.123Z",
        "source": {"VideoSourceConfigurationToken": "vsc1", "Rule": "MyMotionDetectorRule"},
        "is_motion": True,
    }


def test_topic_is_stripped():
    assert parse_motion_event(msg(topic="\n   tns1:Foo/Bar \t\n"))["topic"] == "tns1:Foo/Bar"


@pytest.mark.parametrize("val,expected", [
    ("true", True), ("1", True),
    ("false", False), ("0", False), ("", False), ("yes", False), ("garbage", False),
])
def test_is_motion_conversion(val, expected):
    assert parse_motion_event(msg(data=(("IsMotion", val),)))["is_motion"] is expected


@pytest.mark.parametrize("val,expected", [("true", True), ("1", True), ("false", False), ("0", False)])
def test_state_item_name_also_accepted(val, expected):
    assert parse_motion_event(msg(data=(("State", val),)))["is_motion"] is expected


def test_other_data_items_ignored_when_picking_motion():
    r = parse_motion_event(msg(data=(("Other", "true"), ("IsMotion", "false"))))
    assert r["is_motion"] is False
    r = parse_motion_event(msg(data=(("Other", "false"), ("IsMotion", "true"))))
    assert r["is_motion"] is True


def test_source_only_includes_source_items_not_data_items():
    r = parse_motion_event(msg(data=(("IsMotion", "true"), ("Extra", "x"))))
    assert "IsMotion" not in r["source"] and "Extra" not in r["source"]
    assert len(r["source"]) == 2


def test_empty_source():
    assert parse_motion_event(msg(source=()))["source"] == {}


def test_single_source_item():
    r = parse_motion_event(msg(source=(("VideoSourceToken", "v1"),)))
    assert r["source"] == {"VideoSourceToken": "v1"}


@pytest.mark.parametrize("pw,pt", [("n", "t"), ("a", "b"), ("ns2", "ns3"), ("wsnt", "tt")])
def test_different_prefixes(pw, pt):
    r = parse_motion_event(msg(p_wsnt=pw, p_tt=pt))
    assert r["topic"] == TOPIC
    assert r["utc_time"] == "2024-05-01T12:30:45.123Z"
    assert r["source"]["Rule"] == "MyMotionDetectorRule"
    assert r["is_motion"] is True


def test_default_namespace_no_prefix():
    xml = (
        f'<NotificationMessage xmlns="{WSNT}" xmlns:tt="{TT}">'
        f"<Topic>{TOPIC}</Topic>"
        "<Message>"
        '<tt:Message UtcTime="2024-01-01T00:00:00Z">'
        '<tt:Source><tt:SimpleItem Name="Rule" Value="r"/></tt:Source>'
        '<tt:Data><tt:SimpleItem Name="IsMotion" Value="1"/></tt:Data>'
        "</tt:Message></Message></NotificationMessage>"
    )
    r = parse_motion_event(xml)
    assert r["topic"] == TOPIC and r["is_motion"] is True and r["source"] == {"Rule": "r"}


def test_wrapped_in_soap_envelope():
    inner = msg(decl=False)
    xml = (
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" '
        f'xmlns:wsnt="{WSNT}" xmlns:tt="{TT}" xmlns:wsa="{WSA}">'
        "<s:Header><wsa:Action>http://docs.oasis-open.org/wsn/bw-2/NotificationConsumer/Notify</wsa:Action></s:Header>"
        f"<s:Body><wsnt:Notify>{inner}</wsnt:Notify></s:Body></s:Envelope>"
    )
    r = parse_motion_event(xml)
    assert r["topic"] == TOPIC
    assert r["utc_time"] == "2024-05-01T12:30:45.123Z"
    assert r["is_motion"] is True
    assert r["source"]["VideoSourceConfigurationToken"] == "vsc1"


def test_soap_envelope_with_different_prefixes():
    inner = msg(p_wsnt="b", p_tt="x", decl=False)
    xml = (
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" '
        f'xmlns:b="{WSNT}" xmlns:x="{TT}">'
        f"<soap:Body><b:Notify>{inner}</b:Notify></soap:Body></soap:Envelope>"
    )
    r = parse_motion_event(xml)
    assert r["is_motion"] is True and r["topic"] == TOPIC


def test_return_types_and_keys():
    r = parse_motion_event(msg())
    assert set(r) == {"topic", "utc_time", "source", "is_motion"}
    assert isinstance(r["topic"], str) and isinstance(r["utc_time"], str)
    assert isinstance(r["source"], dict) and isinstance(r["is_motion"], bool)


def test_utc_time_returned_verbatim():
    assert parse_motion_event(msg(utc="2020-02-29T23:59:59Z"))["utc_time"] == "2020-02-29T23:59:59Z"


def test_xml_declaration_and_whitespace_between_elements():
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + msg().replace("><", ">\n  <")
    r = parse_motion_event(xml)
    assert r["is_motion"] is True and r["topic"] == TOPIC
