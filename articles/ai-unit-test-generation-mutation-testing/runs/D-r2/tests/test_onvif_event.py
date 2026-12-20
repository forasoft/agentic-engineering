"""Unit tests for onvif_event.parse_motion_event (ONVIF WS-BaseNotification motion events)."""
import xml.etree.ElementTree as ET

import pytest
from hypothesis import given, strategies as st

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"


def notification(
    topic="tns1:RuleEngine/CellMotionDetector/Motion",
    utc="2024-05-01T12:34:56Z",
    source=(("VideoSourceConfigurationToken", "VideoSrc_1"), ("VideoAnalyticsConfigurationToken", "Analytics_1"), ("Rule", "MyMotionDetectorRule")),
    data=(("IsMotion", "true"),),
    include_source=True,
    include_data=True,
    property_op="Changed",
):
    src = ""
    if include_source:
        src = "<tt:Source>" + "".join(f'<tt:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source) + "</tt:Source>"
    dat = ""
    if include_data:
        dat = "<tt:Data>" + "".join(f'<tt:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data) + "</tt:Data>"
    return (
        f'<wsnt:NotificationMessage xmlns:wsnt="{WSNT}" xmlns:tt="{TT}" xmlns:tns1="http://www.onvif.org/ver10/topics">'
        f'<wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">{topic}</wsnt:Topic>'
        f"<wsnt:Message>"
        f'<tt:Message UtcTime="{utc}" PropertyOperation="{property_op}">{src}<tt:Key/>{dat}</tt:Message>'
        f"</wsnt:Message></wsnt:NotificationMessage>"
    )


def soap_envelope(*messages):
    body = "".join(messages)
    return (
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
        f'<s:Body><tev:PullMessagesResponse xmlns:tev="http://www.onvif.org/ver10/events/wsdl">'
        "<tev:CurrentTime>2024-05-01T12:34:57Z</tev:CurrentTime>"
        "<tev:TerminationTime>2024-05-01T12:44:57Z</tev:TerminationTime>"
        f"{body}</tev:PullMessagesResponse></s:Body></s:Envelope>"
    )


def test_bare_notification_message():
    assert parse_motion_event(notification()) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": {
            "VideoSourceConfigurationToken": "VideoSrc_1",
            "VideoAnalyticsConfigurationToken": "Analytics_1",
            "Rule": "MyMotionDetectorRule",
        },
        "is_motion": True,
    }


def test_notification_inside_pullmessages_soap_envelope():
    assert parse_motion_event(soap_envelope(notification())) == parse_motion_event(notification())


def test_first_notification_is_used_when_several_present():
    xml = soap_envelope(notification(utc="2024-01-01T00:00:00Z"), notification(utc="2024-01-01T00:00:05Z", data=(("IsMotion", "false"),)))
    res = parse_motion_event(xml)
    assert res["utc_time"] == "2024-01-01T00:00:00Z"
    assert res["is_motion"] is True


def test_motion_false():
    assert parse_motion_event(notification(data=(("IsMotion", "false"),)))["is_motion"] is False


def test_data_without_ismotion_item_is_not_motion():
    assert parse_motion_event(notification(data=(("Other", "true"),)))["is_motion"] is False


def test_ismotion_found_among_other_data_items():
    res = parse_motion_event(notification(data=(("Level", "42"), ("IsMotion", "true"))))
    assert res["is_motion"] is True


def test_topic_whitespace_is_stripped():
    xml = notification(topic="\n    tns1:VideoSource/MotionAlarm  \n")
    assert parse_motion_event(xml)["topic"] == "tns1:VideoSource/MotionAlarm"


def test_empty_source_gives_empty_dict():
    assert parse_motion_event(notification(source=()))["source"] == {}


def test_missing_utc_time_gives_none():
    xml = notification().replace(' UtcTime="2024-05-01T12:34:56Z"', "")
    assert parse_motion_event(xml)["utc_time"] is None


def test_is_motion_is_a_real_bool():
    assert type(parse_motion_event(notification())["is_motion"]) is bool


def test_malformed_xml_raises_parse_error():
    with pytest.raises(ET.ParseError):
        parse_motion_event("<wsnt:NotificationMessage")


# ---- Spec-driven expectations (ONVIF Core / XML Schema) ----

@pytest.mark.parametrize("value", ["1", " true "])
def test_xs_boolean_true_lexical_forms(value):
    # SimpleItem values are xs:boolean; "1" is a valid lexical form of true and whitespace collapses.
    assert parse_motion_event(notification(data=(("IsMotion", value),)))["is_motion"] is True


def test_missing_source_element_is_tolerated():
    # tt:Message/Source is optional (minOccurs=0) in the ONVIF schema.
    res = parse_motion_event(notification(include_source=False))
    assert res["source"] == {}
    assert res["is_motion"] is True


def test_missing_data_element_is_not_motion():
    # tt:Message/Data is optional too; absence must not crash the parser.
    assert parse_motion_event(notification(include_data=False))["is_motion"] is False


# ---- Property-based ----

name_st = st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_", min_size=1, max_size=12)


@given(
    source=st.dictionaries(name_st, name_st, max_size=5),
    motion=st.booleans(),
)
def test_source_items_and_motion_round_trip(source, motion):
    xml = notification(source=tuple(source.items()), data=(("IsMotion", "true" if motion else "false"),))
    res = parse_motion_event(xml)
    assert res["source"] == source
    assert res["is_motion"] is motion
