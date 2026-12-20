"""Tests for onvif_event.parse_motion_event (spec/onvif_event.md)."""
import pytest
from hypothesis import given, strategies as st

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"
SOAP = "http://www.w3.org/2003/05/soap-envelope"


def notification(value="true", name="IsMotion", wsnt="wsnt", tt="tt",
                 topic="tns1:RuleEngine/CellMotionDetector/Motion",
                 utc="2024-05-01T12:34:56Z", source=None, data_extra=""):
    if source is None:
        source = [("VideoSourceConfigurationToken", "VideoSourceToken"),
                  ("VideoAnalyticsConfigurationToken", "VideoAnalyticsToken"),
                  ("Rule", "MyMotionDetectorRule")]
    items = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source)
    return (
        f'<{wsnt}:NotificationMessage xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}" xmlns:tns1="{TNS1}">'
        f'<{wsnt}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f'  {topic}\n  </{wsnt}:Topic>'
        f'<{wsnt}:Message>'
        f'<{tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f'<{tt}:Source>{items}</{tt}:Source>'
        f'<{tt}:Data>{data_extra}<{tt}:SimpleItem Name="{name}" Value="{value}"/></{tt}:Data>'
        f'</{tt}:Message>'
        f'</{wsnt}:Message>'
        f'</{wsnt}:NotificationMessage>'
    )


def envelope(inner):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<env:Envelope xmlns:env="{SOAP}" xmlns:wsnt="{WSNT}">'
        f'<env:Header/><env:Body><wsnt:Notify>{inner}</wsnt:Notify></env:Body></env:Envelope>'
    )


EXPECTED_SOURCE = {
    "VideoSourceConfigurationToken": "VideoSourceToken",
    "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
    "Rule": "MyMotionDetectorRule",
}


def test_bare_notification_message():
    assert parse_motion_event(notification()) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_wrapped_in_soap_envelope():
    assert parse_motion_event(envelope(notification(value="false"))) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": False,
    }


def test_topic_is_stripped():
    r = parse_motion_event(notification(topic="tns1:VideoSource/MotionAlarm"))
    assert r["topic"] == "tns1:VideoSource/MotionAlarm"


def test_utc_time_kept_verbatim():
    r = parse_motion_event(notification(utc="2024-05-01T12:34:56.789+02:00"))
    assert r["utc_time"] == "2024-05-01T12:34:56.789+02:00"


@pytest.mark.parametrize("value,expected", [
    ("true", True), ("1", True),
    ("false", False), ("0", False), ("", False), ("yes", False), ("on", False),
])
def test_is_motion_conversion(value, expected):
    assert parse_motion_event(notification(value=value))["is_motion"] is expected


@pytest.mark.parametrize("value,expected", [("true", True), ("1", True), ("false", False), ("0", False)])
def test_state_item_name(value, expected):
    # e.g. tns1:VideoSource/MotionAlarm uses Name="State"
    r = parse_motion_event(notification(name="State", value=value, topic="tns1:VideoSource/MotionAlarm",
                                        source=[("Source", "VideoSource_1")]))
    assert r["is_motion"] is expected
    assert r["source"] == {"Source": "VideoSource_1"}


def test_other_data_items_ignored():
    extra = f'<tt:SimpleItem Name="Confidence" Value="1"/>'
    assert parse_motion_event(notification(value="false", data_extra=extra))["is_motion"] is False


def test_is_motion_is_real_bool():
    r = parse_motion_event(notification())
    assert type(r["is_motion"]) is bool


def test_different_prefixes():
    xml = notification(wsnt="b2", tt="onvif")
    r = parse_motion_event(xml)
    assert r["source"] == EXPECTED_SOURCE
    assert r["is_motion"] is True
    assert r["utc_time"] == "2024-05-01T12:34:56Z"


def test_default_namespace_for_onvif_schema():
    xml = (
        f'<wsnt:NotificationMessage xmlns:wsnt="{WSNT}">'
        f'<wsnt:Topic>tns1:RuleEngine/CellMotionDetector/Motion</wsnt:Topic>'
        f'<wsnt:Message><Message xmlns="{TT}" UtcTime="2024-01-01T00:00:00Z">'
        f'<Source><SimpleItem Name="Rule" Value="R1"/></Source>'
        f'<Data><SimpleItem Name="IsMotion" Value="1"/></Data>'
        f'</Message></wsnt:Message></wsnt:NotificationMessage>'
    )
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-01-01T00:00:00Z",
        "source": {"Rule": "R1"},
        "is_motion": True,
    }


def test_envelope_with_different_prefixes():
    inner = notification(wsnt="n", tt="sch", value="1")
    xml = f'<s:Envelope xmlns:s="{SOAP}"><s:Body><n:Notify xmlns:n="{WSNT}">{inner}</n:Notify></s:Body></s:Envelope>'
    r = parse_motion_event(xml)
    assert r["is_motion"] is True
    assert r["source"] == EXPECTED_SOURCE


def test_empty_source():
    r = parse_motion_event(notification(source=[]))
    assert r["source"] == {}


def test_source_and_data_items_not_mixed():
    r = parse_motion_event(notification())
    assert "IsMotion" not in r["source"]


# --- property-based ---------------------------------------------------------

xml_safe = st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-.", min_size=1, max_size=15)
prefix = st.from_regex(r"[a-z][a-z0-9]{0,5}", fullmatch=True).filter(lambda p: p not in ("xml", "xmlns", "tns1"))


@given(
    st.dictionaries(xml_safe, xml_safe, max_size=5),
    st.sampled_from(["true", "1", "false", "0"]),
    st.sampled_from(["IsMotion", "State"]),
    st.tuples(prefix, prefix).filter(lambda t: t[0] != t[1]),
    st.booleans(),
)
def test_property_roundtrip(source, value, name, prefixes, wrapped):
    xml = notification(value=value, name=name, wsnt=prefixes[0], tt=prefixes[1], source=list(source.items()))
    if wrapped:
        xml = envelope(xml)
    r = parse_motion_event(xml)
    assert r["source"] == source
    assert r["is_motion"] is (value in ("true", "1"))
    assert r["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"
