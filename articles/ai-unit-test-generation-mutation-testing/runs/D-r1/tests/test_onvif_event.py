"""Tests for onvif_event.parse_motion_event: extract a motion event from an ONVIF notification."""
import xml.etree.ElementTree as ET

import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"


def notification(value="true", topic="tns1:RuleEngine/CellMotionDetector/Motion",
                 utc="2024-05-01T12:34:56Z", source_items=(("VideoSourceConfigurationToken", "VSC_1"),
                                                           ("VideoAnalyticsConfigurationToken", "VAC_1"),
                                                           ("Rule", "MyMotionDetectorRule")),
                 data_name="IsMotion", operation="Changed"):
    src = "".join(f'<tt:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source_items)
    data = f'<tt:SimpleItem Name="{data_name}" Value="{value}"/>' if data_name else ""
    return (
        f'<wsnt:NotificationMessage xmlns:wsnt="{WSNT}" xmlns:tt="{TT}" xmlns:tns1="{TNS1}">'
        f'<wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f'  {topic}  </wsnt:Topic>'
        f'<wsnt:Message><tt:Message UtcTime="{utc}" PropertyOperation="{operation}">'
        f'<tt:Source>{src}</tt:Source><tt:Data>{data}</tt:Data>'
        f'</tt:Message></wsnt:Message></wsnt:NotificationMessage>'
    )


def soap_envelope(*messages):
    return (
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
        '<s:Body><wsnt:Notify xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2">'
        + "".join(messages) +
        '</wsnt:Notify></s:Body></s:Envelope>'
    )


def test_bare_notification_message_motion_true():
    assert parse_motion_event(notification()) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": {"VideoSourceConfigurationToken": "VSC_1",
                   "VideoAnalyticsConfigurationToken": "VAC_1",
                   "Rule": "MyMotionDetectorRule"},
        "is_motion": True,
    }


def test_motion_false():
    assert parse_motion_event(notification("false"))["is_motion"] is False


def test_wrapped_in_soap_notify_envelope():
    ev = parse_motion_event(soap_envelope(notification()))
    assert ev["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"
    assert ev["is_motion"] is True
    assert ev["source"]["Rule"] == "MyMotionDetectorRule"


def test_bytes_input_with_xml_declaration():
    raw = ('<?xml version="1.0" encoding="UTF-8"?>' + soap_envelope(notification())).encode("utf-8")
    assert parse_motion_event(raw)["is_motion"] is True


def test_topic_whitespace_is_stripped():
    assert parse_motion_event(notification(topic="\n tns1:VideoSource/MotionAlarm \n"))["topic"] == \
        "tns1:VideoSource/MotionAlarm"


def test_initialized_property_operation_still_parsed():
    assert parse_motion_event(notification(operation="Initialized"))["is_motion"] is True


def test_single_source_item():
    ev = parse_motion_event(notification(source_items=(("VideoSourceToken", "VS0"),)))
    assert ev["source"] == {"VideoSourceToken": "VS0"}


def test_empty_source():
    assert parse_motion_event(notification(source_items=()))["source"] == {}


def test_data_without_ismotion_item_is_not_motion():
    assert parse_motion_event(notification(data_name="State"))["is_motion"] is False


def test_empty_data_is_not_motion():
    assert parse_motion_event(notification(data_name=None))["is_motion"] is False


@pytest.mark.parametrize("value", ["TRUE", "yes", "", "on"])
def test_non_boolean_values_are_not_motion(value):
    assert parse_motion_event(notification(value))["is_motion"] is False


# IsMotion is typed xs:boolean, whose lexical space is {true, false, 1, 0}.
def test_xs_boolean_one_means_motion():
    assert parse_motion_event(notification("1"))["is_motion"] is True


def test_xs_boolean_zero_means_no_motion():
    assert parse_motion_event(notification("0"))["is_motion"] is False


def test_malformed_xml_raises():
    with pytest.raises(ET.ParseError):
        parse_motion_event("<wsnt:NotificationMessage")
