"""Unit tests for onvif_event.parse_motion_event (from spec/onvif_event.md)."""
import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
WSA = "http://www.w3.org/2005/08/addressing"
SOAP = "http://www.w3.org/2003/05/soap-envelope"
TOPIC = "tns1:RuleEngine/CellMotionDetector/Motion"


def message(
    wsnt="wsnt",
    tt="tt",
    topic=TOPIC,
    utc="2024-05-01T12:34:56.789Z",
    source=(("VideoSourceConfigurationToken", "vsc1"), ("VideoAnalyticsConfigurationToken", "vac1"), ("Rule", "MyMotionDetectorRule")),
    data=(("IsMotion", "true"),),
    declare_ns=True,
):
    ns = f' xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}"' if declare_ns else ""
    src = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source)
    dat = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data)
    return (
        f"<{wsnt}:NotificationMessage{ns}>"
        f'<{wsnt}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet" '
        f'xmlns:tns1="http://www.onvif.org/ver10/topics">{topic}</{wsnt}:Topic>'
        f"<{wsnt}:Message>"
        f'<{tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f"<{tt}:Source>{src}</{tt}:Source>"
        f"<{tt}:Data>{dat}</{tt}:Data>"
        f"</{tt}:Message>"
        f"</{wsnt}:Message>"
        f"</{wsnt}:NotificationMessage>"
    )


def test_basic_fields():
    res = parse_motion_event(message())
    assert res["topic"] == TOPIC
    assert res["utc_time"] == "2024-05-01T12:34:56.789Z"
    assert res["is_motion"] is True
    assert set(res) == {"topic", "utc_time", "source", "is_motion"}


def test_source_collects_every_simple_item():
    res = parse_motion_event(message())
    assert res["source"] == {
        "VideoSourceConfigurationToken": "vsc1",
        "VideoAnalyticsConfigurationToken": "vac1",
        "Rule": "MyMotionDetectorRule",
    }


def test_source_items_exclude_data_items():
    res = parse_motion_event(message(data=(("IsMotion", "true"), ("Other", "x"))))
    assert "IsMotion" not in res["source"] and "Other" not in res["source"]


def test_empty_source():
    assert parse_motion_event(message(source=()))["source"] == {}


@pytest.mark.parametrize(
    "value,expected",
    [("true", True), ("1", True), ("false", False), ("0", False), ("no", False), ("", False), ("garbage", False)],
)
def test_is_motion_conversion(value, expected):
    assert parse_motion_event(message(data=(("IsMotion", value),)))["is_motion"] is expected


@pytest.mark.parametrize("value,expected", [("true", True), ("1", True), ("false", False), ("0", False)])
def test_state_item_also_accepted(value, expected):
    assert parse_motion_event(message(data=(("State", value),)))["is_motion"] is expected


def test_is_motion_picked_among_other_data_items():
    res = parse_motion_event(message(data=(("Foo", "true"), ("IsMotion", "false"), ("Bar", "true"))))
    assert res["is_motion"] is False
    res = parse_motion_event(message(data=(("Foo", "false"), ("IsMotion", "true"))))
    assert res["is_motion"] is True


def test_topic_is_stripped():
    res = parse_motion_event(message(topic=f"\n    {TOPIC}\t \n  "))
    assert res["topic"] == TOPIC


@pytest.mark.parametrize(
    "wsnt,tt",
    [("wsnt", "tt"), ("n1", "n2"), ("a", "b"), ("ns0", "ns1"), ("wsnt-x", "tt-x")],
)
def test_prefix_independent(wsnt, tt):
    res = parse_motion_event(message(wsnt=wsnt, tt=tt))
    assert res["topic"] == TOPIC
    assert res["utc_time"] == "2024-05-01T12:34:56.789Z"
    assert res["source"]["Rule"] == "MyMotionDetectorRule"
    assert res["is_motion"] is True


def test_default_namespace_elements():
    xml = (
        f'<NotificationMessage xmlns="{WSNT}" xmlns:tt="{TT}">'
        f"<Topic>{TOPIC}</Topic>"
        "<Message>"
        '<tt:Message UtcTime="2024-01-01T00:00:00Z">'
        '<tt:Source><tt:SimpleItem Name="Rule" Value="r"/></tt:Source>'
        '<tt:Data><tt:SimpleItem Name="IsMotion" Value="1"/></tt:Data>'
        "</tt:Message></Message></NotificationMessage>"
    )
    res = parse_motion_event(xml)
    assert res == {
        "topic": TOPIC,
        "utc_time": "2024-01-01T00:00:00Z",
        "source": {"Rule": "r"},
        "is_motion": True,
    }


def test_wrapped_in_soap_envelope():
    inner = message()
    xml = (
        f'<s:Envelope xmlns:s="{SOAP}" xmlns:wsa="{WSA}">'
        '<s:Header><wsa:Action>http://docs.oasis-open.org/wsn/bw-2/NotificationConsumer/Notify</wsa:Action></s:Header>'
        f"<s:Body><wsnt:Notify xmlns:wsnt=\"{WSNT}\">{inner}</wsnt:Notify></s:Body>"
        "</s:Envelope>"
    )
    res = parse_motion_event(xml)
    assert res["topic"] == TOPIC
    assert res["is_motion"] is True
    assert res["source"]["VideoSourceConfigurationToken"] == "vsc1"


def test_inner_namespace_declarations_inherited_from_envelope():
    xml = (
        f'<e:Envelope xmlns:e="{SOAP}" xmlns:w="{WSNT}" xmlns:t="{TT}"><e:Body>'
        + message(wsnt="w", tt="t", declare_ns=False)
        + "</e:Body></e:Envelope>"
    )
    assert parse_motion_event(xml)["utc_time"] == "2024-05-01T12:34:56.789Z"


def test_xml_declaration_allowed_in_str_input():
    xml = '<?xml version="1.0" encoding="UTF-8"?>' + message()
    assert parse_motion_event(xml)["is_motion"] is True


def test_utc_time_returned_verbatim_as_str():
    res = parse_motion_event(message(utc="2020-02-29T23:59:59Z"))
    assert res["utc_time"] == "2020-02-29T23:59:59Z"
    assert isinstance(res["utc_time"], str)


def test_return_types():
    res = parse_motion_event(message())
    assert isinstance(res["topic"], str)
    assert isinstance(res["source"], dict)
    assert isinstance(res["is_motion"], bool)
