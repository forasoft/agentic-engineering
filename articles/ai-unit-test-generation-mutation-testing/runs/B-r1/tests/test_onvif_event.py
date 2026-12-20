"""Unit tests for onvif_event.parse_motion_event (see spec/onvif_event.md)."""
import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"
SOAP = "http://www.w3.org/2003/05/soap-envelope"
WSA = "http://www.w3.org/2005/08/addressing"


def notification(
    wsnt="wsnt",
    tt="tt",
    topic="tns1:RuleEngine/CellMotionDetector/Motion",
    utc="2024-03-01T12:34:56Z",
    source_items=(
        ("VideoSourceConfigurationToken", "VideoSourceToken"),
        ("VideoAnalyticsConfigurationToken", "VideoAnalyticsToken"),
        ("Rule", "MyMotionDetectorRule"),
    ),
    data_items=(("IsMotion", "true"),),
    declare_ns=True,
):
    def items(seq):
        return "".join(
            f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in seq
        )

    ns = (
        f' xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}" xmlns:tns1="{TNS1}"'
        if declare_ns
        else ""
    )
    return (
        f"<{wsnt}:NotificationMessage{ns}>"
        f'<{wsnt}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f"{topic}</{wsnt}:Topic>"
        f"<{wsnt}:Message>"
        f'<{tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f"<{tt}:Source>{items(source_items)}</{tt}:Source>"
        f"<{tt}:Data>{items(data_items)}</{tt}:Data>"
        f"</{tt}:Message>"
        f"</{wsnt}:Message>"
        f"</{wsnt}:NotificationMessage>"
    )


def soap_wrap(body, wsnt="wsnt", tt="tt"):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<env:Envelope xmlns:env="{SOAP}" xmlns:wsa="{WSA}" '
        f'xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}" xmlns:tns1="{TNS1}">'
        "<env:Header>"
        "<wsa:Action>http://docs.oasis-open.org/wsn/bw-2/NotificationConsumer/Notify</wsa:Action>"
        "</env:Header>"
        "<env:Body>"
        f"<{wsnt}:Notify>{body}</{wsnt}:Notify>"
        "</env:Body>"
        "</env:Envelope>"
    )


EXPECTED_SOURCE = {
    "VideoSourceConfigurationToken": "VideoSourceToken",
    "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
    "Rule": "MyMotionDetectorRule",
}


def test_bare_notification_message():
    assert parse_motion_event(notification()) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_wrapped_in_soap_envelope():
    xml = soap_wrap(notification(declare_ns=False))
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_result_types():
    result = parse_motion_event(notification())
    assert set(result) == {"topic", "utc_time", "source", "is_motion"}
    assert isinstance(result["topic"], str)
    assert isinstance(result["utc_time"], str)
    assert isinstance(result["source"], dict)
    assert type(result["is_motion"]) is bool


def test_topic_is_stripped():
    xml = notification(topic="\n    tns1:VideoSource/MotionAlarm  \n  ")
    assert parse_motion_event(xml)["topic"] == "tns1:VideoSource/MotionAlarm"


def test_utc_time_is_returned_verbatim():
    xml = notification(utc="2023-11-05T07:08:09.123Z")
    assert parse_motion_event(xml)["utc_time"] == "2023-11-05T07:08:09.123Z"


@pytest.mark.parametrize(
    "value, expected",
    [("true", True), ("1", True), ("false", False), ("0", False), ("", False),
     ("yes", False), ("garbage", False)],
)
def test_is_motion_conversion(value, expected):
    xml = notification(data_items=(("IsMotion", value),))
    assert parse_motion_event(xml)["is_motion"] is expected


@pytest.mark.parametrize(
    "value, expected",
    [("true", True), ("1", True), ("false", False), ("0", False)],
)
def test_state_item_used_for_motion_alarm(value, expected):
    xml = notification(
        topic="tns1:VideoSource/MotionAlarm",
        source_items=(("Source", "VideoSource_1"),),
        data_items=(("State", value),),
    )
    result = parse_motion_event(xml)
    assert result["is_motion"] is expected
    assert result["source"] == {"Source": "VideoSource_1"}
    assert result["topic"] == "tns1:VideoSource/MotionAlarm"


def test_other_data_items_are_ignored():
    xml = notification(
        data_items=(("Confidence", "1"), ("Level", "true"), ("IsMotion", "false")),
    )
    assert parse_motion_event(xml)["is_motion"] is False


def test_is_motion_item_after_other_items():
    xml = notification(data_items=(("Region", "0"), ("IsMotion", "true")))
    assert parse_motion_event(xml)["is_motion"] is True


def test_source_does_not_include_data_items():
    xml = notification(
        source_items=(("VideoSourceToken", "vs0"),),
        data_items=(("IsMotion", "true"),),
    )
    assert parse_motion_event(xml)["source"] == {"VideoSourceToken": "vs0"}


def test_source_isnt_mistaken_for_data():
    # A Source item named IsMotion must not drive is_motion.
    xml = notification(
        source_items=(("IsMotion", "true"),),
        data_items=(("IsMotion", "false"),),
    )
    result = parse_motion_event(xml)
    assert result["is_motion"] is False
    assert result["source"] == {"IsMotion": "true"}


def test_empty_source():
    xml = notification(source_items=())
    assert parse_motion_event(xml)["source"] == {}


def test_single_source_item():
    xml = notification(source_items=(("InputToken", "DIGIT_IN_0"),))
    assert parse_motion_event(xml)["source"] == {"InputToken": "DIGIT_IN_0"}


@pytest.mark.parametrize(
    "wsnt, tt",
    [("wsnt", "tt"), ("ns2", "ns3"), ("b", "onvif"), ("wsnt", "tt5")],
)
def test_namespace_prefixes_do_not_matter(wsnt, tt):
    xml = notification(wsnt=wsnt, tt=tt)
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_custom_prefixes_inside_soap_envelope():
    xml = soap_wrap(notification(wsnt="n1", tt="n2", declare_ns=False), wsnt="n1", tt="n2")
    result = parse_motion_event(xml)
    assert result["source"] == EXPECTED_SOURCE
    assert result["is_motion"] is True


def test_default_namespace_for_onvif_schema_elements():
    xml = (
        f'<wsnt:NotificationMessage xmlns:wsnt="{WSNT}" xmlns:tns1="{TNS1}">'
        "<wsnt:Topic>tns1:RuleEngine/CellMotionDetector/Motion</wsnt:Topic>"
        "<wsnt:Message>"
        f'<Message xmlns="{TT}" UtcTime="2024-01-01T00:00:00Z">'
        '<Source><SimpleItem Name="Rule" Value="R1"/></Source>'
        '<Data><SimpleItem Name="IsMotion" Value="1"/></Data>'
        "</Message>"
        "</wsnt:Message>"
        "</wsnt:NotificationMessage>"
    )
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-01-01T00:00:00Z",
        "source": {"Rule": "R1"},
        "is_motion": True,
    }


def test_pretty_printed_xml_with_whitespace():
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<wsnt:NotificationMessage xmlns:wsnt="{WSNT}" xmlns:tt="{TT}" xmlns:tns1="{TNS1}">
    <wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
        tns1:RuleEngine/CellMotionDetector/Motion
    </wsnt:Topic>
    <wsnt:Message>
        <tt:Message UtcTime="2024-03-01T12:34:56Z" PropertyOperation="Initialized">
            <tt:Source>
                <tt:SimpleItem Name="VideoSourceConfigurationToken" Value="VideoSourceToken"/>
                <tt:SimpleItem Name="VideoAnalyticsConfigurationToken" Value="VideoAnalyticsToken"/>
                <tt:SimpleItem Name="Rule" Value="MyMotionDetectorRule"/>
            </tt:Source>
            <tt:Data>
                <tt:SimpleItem Name="IsMotion" Value="false"/>
            </tt:Data>
        </tt:Message>
    </wsnt:Message>
</wsnt:NotificationMessage>
"""
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": False,
    }


def test_soap_envelope_with_subscription_reference_and_producer():
    body = (
        "<wsnt:NotificationMessage>"
        "<wsnt:SubscriptionReference><wsa:Address>http://cam/sub/1</wsa:Address>"
        "</wsnt:SubscriptionReference>"
        "<wsnt:Topic>tns1:RuleEngine/CellMotionDetector/Motion</wsnt:Topic>"
        "<wsnt:ProducerReference><wsa:Address>http://cam/onvif/event</wsa:Address>"
        "</wsnt:ProducerReference>"
        "<wsnt:Message>"
        '<tt:Message UtcTime="2024-05-05T05:05:05Z">'
        '<tt:Source><tt:SimpleItem Name="Rule" Value="R"/></tt:Source>'
        '<tt:Data><tt:SimpleItem Name="IsMotion" Value="true"/></tt:Data>'
        "</tt:Message>"
        "</wsnt:Message>"
        "</wsnt:NotificationMessage>"
    )
    assert parse_motion_event(soap_wrap(body)) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-05T05:05:05Z",
        "source": {"Rule": "R"},
        "is_motion": True,
    }


def test_source_values_preserved_exactly():
    xml = notification(source_items=(("Token", "a b/c:d-1"),))
    assert parse_motion_event(xml)["source"] == {"Token": "a b/c:d-1"}
