"""Tests for onvif_event.parse_motion_event (spec/onvif_event.md)."""
import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"
SOAP = "http://www.w3.org/2003/05/soap-envelope"


def notification(
    *,
    wsnt="wsnt",
    tt="tt",
    topic="tns1:RuleEngine/CellMotionDetector/Motion",
    utc="2024-05-01T12:34:56.789Z",
    source_items=(("VideoSourceConfigurationToken", "VideoSourceToken"),
                  ("VideoAnalyticsConfigurationToken", "VideoAnalyticsToken"),
                  ("Rule", "MyMotionDetectorRule")),
    data_items=(("IsMotion", "true"),),
    topic_ws="",
):
    src = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source_items)
    data = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data_items)
    return (
        f'<{wsnt}:NotificationMessage xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}" xmlns:tns1="{TNS1}">'
        f'<{wsnt}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f"{topic_ws}{topic}{topic_ws}</{wsnt}:Topic>"
        f"<{wsnt}:Message>"
        f'<{tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f"<{tt}:Source>{src}</{tt}:Source>"
        f"<{tt}:Data>{data}</{tt}:Data>"
        f"</{tt}:Message>"
        f"</{wsnt}:Message>"
        f"</{wsnt}:NotificationMessage>"
    )


def soap_wrap(inner, env="s"):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<{env}:Envelope xmlns:{env}="{SOAP}" xmlns:wsa="http://www.w3.org/2005/08/addressing">'
        f"<{env}:Header><wsa:Action>http://docs.oasis-open.org/wsn/bw-2/NotificationConsumer/Notify</wsa:Action></{env}:Header>"
        f'<{env}:Body><wsnt:Notify xmlns:wsnt="{WSNT}">{inner}</wsnt:Notify></{env}:Body>'
        f"</{env}:Envelope>"
    )


EXPECTED_SOURCE = {
    "VideoSourceConfigurationToken": "VideoSourceToken",
    "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
    "Rule": "MyMotionDetectorRule",
}


def test_bare_notification_message():
    assert parse_motion_event(notification()) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56.789Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_wrapped_in_soap_envelope():
    result = parse_motion_event(soap_wrap(notification()))
    assert result["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"
    assert result["utc_time"] == "2024-05-01T12:34:56.789Z"
    assert result["source"] == EXPECTED_SOURCE
    assert result["is_motion"] is True


def test_soap_11_envelope():
    xml = soap_wrap(notification()).replace(SOAP, "http://schemas.xmlsoap.org/soap/envelope/")
    assert parse_motion_event(xml)["is_motion"] is True


def test_topic_is_stripped():
    result = parse_motion_event(notification(topic_ws="\n      "))
    assert result["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"


@pytest.mark.parametrize(
    "value, expected",
    [
        ("true", True),
        ("1", True),
        ("false", False),
        ("0", False),
        ("", False),
        ("yes", False),
    ],
)
def test_is_motion_values(value, expected):
    result = parse_motion_event(notification(data_items=(("IsMotion", value),)))
    assert result["is_motion"] is expected


@pytest.mark.parametrize("value, expected", [("true", True), ("1", True), ("false", False), ("0", False)])
def test_state_item_is_used_for_motion(value, expected):
    # Many cameras publish tns1:VideoSource/MotionAlarm with a "State" item.
    xml = notification(
        topic="tns1:VideoSource/MotionAlarm",
        source_items=(("Source", "VideoSource_1"),),
        data_items=(("State", value),),
    )
    result = parse_motion_event(xml)
    assert result["is_motion"] is expected
    assert result["source"] == {"Source": "VideoSource_1"}
    assert result["topic"] == "tns1:VideoSource/MotionAlarm"


def test_motion_item_not_first_in_data():
    xml = notification(data_items=(("Other", "true"), ("IsMotion", "true")))
    assert parse_motion_event(xml)["is_motion"] is True


def test_other_data_items_do_not_count_as_motion():
    xml = notification(data_items=(("Other", "true"), ("IsMotion", "false")))
    assert parse_motion_event(xml)["is_motion"] is False


def test_source_item_named_ismotion_is_not_data():
    xml = notification(
        source_items=(("IsMotion", "true"),),
        data_items=(("IsMotion", "false"),),
    )
    result = parse_motion_event(xml)
    assert result["is_motion"] is False
    assert result["source"] == {"IsMotion": "true"}


def test_empty_source():
    assert parse_motion_event(notification(source_items=()))["source"] == {}


@pytest.mark.parametrize(
    "wsnt_prefix, tt_prefix",
    [("wsnt", "tt"), ("ns1", "ns2"), ("b2", "onvif"), ("n", "t")],
)
def test_namespace_prefixes_may_differ(wsnt_prefix, tt_prefix):
    xml = notification(wsnt=wsnt_prefix, tt=tt_prefix)
    result = parse_motion_event(xml)
    assert result["source"] == EXPECTED_SOURCE
    assert result["is_motion"] is True
    assert result["utc_time"] == "2024-05-01T12:34:56.789Z"


def test_default_namespace_instead_of_prefix():
    xml = (
        f'<NotificationMessage xmlns="{WSNT}">'
        f"<Topic>tns1:RuleEngine/CellMotionDetector/Motion</Topic>"
        f"<Message>"
        f'<Message xmlns="{TT}" UtcTime="2024-01-01T00:00:00Z">'
        f'<Source><SimpleItem Name="Rule" Value="R1"/></Source>'
        f'<Data><SimpleItem Name="IsMotion" Value="true"/></Data>'
        f"</Message>"
        f"</Message>"
        f"</NotificationMessage>"
    )
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-01-01T00:00:00Z",
        "source": {"Rule": "R1"},
        "is_motion": True,
    }


def test_soap_envelope_with_unusual_prefixes():
    inner = notification(wsnt="x", tt="y")
    xml = (
        f'<env:Envelope xmlns:env="{SOAP}"><env:Body>'
        f'<a:Notify xmlns:a="{WSNT}">{inner}</a:Notify>'
        f"</env:Body></env:Envelope>"
    )
    result = parse_motion_event(xml)
    assert result["is_motion"] is True
    assert result["source"] == EXPECTED_SOURCE


def test_result_types():
    result = parse_motion_event(notification())
    assert set(result) == {"topic", "utc_time", "source", "is_motion"}
    assert isinstance(result["topic"], str)
    assert isinstance(result["utc_time"], str)
    assert isinstance(result["source"], dict)
    assert isinstance(result["is_motion"], bool)
