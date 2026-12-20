"""Tests for onvif_event.parse_motion_event: parse ONVIF motion notifications."""
import xml.etree.ElementTree as ET

import pytest
from hypothesis import given, strategies as st

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"


def notification(value="true", utc="2026-12-20T10:15:30Z", topic="tns1:VideoSource/MotionAlarm",
                 sources=(("VideoSourceConfigurationToken", "VSC_1"),), data_name="IsMotion",
                 include_data=True):
    src = "".join(f'<tt:SimpleItem Name="{n}" Value="{v}"/>' for n, v in sources)
    data = f'<tt:Data><tt:SimpleItem Name="{data_name}" Value="{value}"/></tt:Data>' if include_data else ""
    return (
        f'<wsnt:NotificationMessage xmlns:wsnt="{WSNT}" xmlns:tt="{TT}" '
        f'xmlns:tns1="http://www.onvif.org/ver10/topics">'
        f'<wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">{topic}</wsnt:Topic>'
        f'<wsnt:Message><tt:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f"<tt:Source>{src}</tt:Source>{data}"
        f"</tt:Message></wsnt:Message></wsnt:NotificationMessage>"
    )


def soap_envelope(*messages):
    return (
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
        f'<s:Body><wsnt:Notify xmlns:wsnt="{WSNT}">{"".join(messages)}</wsnt:Notify></s:Body></s:Envelope>'
    )


class TestParsing:
    def test_bare_notification_message(self):
        assert parse_motion_event(notification()) == {
            "topic": "tns1:VideoSource/MotionAlarm",
            "utc_time": "2026-12-20T10:15:30Z",
            "source": {"VideoSourceConfigurationToken": "VSC_1"},
            "is_motion": True,
        }

    def test_notification_inside_soap_envelope(self):
        assert parse_motion_event(soap_envelope(notification())) == parse_motion_event(notification())

    def test_motion_false(self):
        assert parse_motion_event(notification(value="false"))["is_motion"] is False

    def test_topic_whitespace_is_stripped(self):
        result = parse_motion_event(notification(topic="\n   tns1:RuleEngine/CellMotionDetector/Motion  \n"))
        assert result["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"

    def test_multiple_source_items(self):
        sources = (
            ("VideoSourceConfigurationToken", "VSC_1"),
            ("VideoAnalyticsConfigurationToken", "VAC_1"),
            ("Rule", "MyMotionDetectorRule"),
        )
        assert parse_motion_event(notification(sources=sources))["source"] == dict(sources)

    def test_empty_source(self):
        assert parse_motion_event(notification(sources=()))["source"] == {}

    def test_missing_is_motion_item_means_no_motion(self):
        assert parse_motion_event(notification(data_name="State"))["is_motion"] is False

    def test_first_notification_used_when_several(self):
        xml = soap_envelope(notification(value="true", utc="2026-01-01T00:00:00Z"),
                            notification(value="false", utc="2026-01-01T00:00:01Z"))
        result = parse_motion_event(xml)
        assert result["utc_time"] == "2026-01-01T00:00:00Z"
        assert result["is_motion"] is True

    def test_accepts_bytes(self):
        assert parse_motion_event(notification().encode("utf-8"))["is_motion"] is True

    def test_namespace_prefixes_do_not_matter(self):
        xml = notification().replace("wsnt:", "b:").replace("xmlns:wsnt", "xmlns:b").replace("tt:", "x:").replace(
            "xmlns:tt", "xmlns:x")
        assert parse_motion_event(xml) == parse_motion_event(notification())

    def test_malformed_xml_raises(self):
        with pytest.raises(ET.ParseError):
            parse_motion_event("<wsnt:NotificationMessage")


class TestBooleanValues:
    """IsMotion is xs:boolean, whose lexical space is {true, false, 1, 0}."""

    def test_numeric_true(self):
        assert parse_motion_event(notification(value="1"))["is_motion"] is True

    def test_numeric_false(self):
        assert parse_motion_event(notification(value="0"))["is_motion"] is False


class TestRobustness:
    def test_message_without_data_element(self):
        result = parse_motion_event(notification(include_data=False))
        assert result["is_motion"] is False


token = st.text(alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-", min_size=1, max_size=20)


@given(
    sources=st.dictionaries(token, token, max_size=5),
    motion=st.booleans(),
    utc=st.datetimes().map(lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")),
)
def test_round_trip(sources, motion, utc):
    xml = notification(value="true" if motion else "false", utc=utc, sources=tuple(sources.items()))
    result = parse_motion_event(xml)
    assert result["source"] == sources
    assert result["is_motion"] is motion
    assert result["utc_time"] == utc
