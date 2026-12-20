"""Unit tests for onvif_event.parse_motion_event (see spec/onvif_event.md)."""
import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"
SOAP = "http://www.w3.org/2003/05/soap-envelope"
WSA = "http://www.w3.org/2005/08/addressing"


def notification(data_items, source_items=(("VideoSourceConfigurationToken", "VideoSourceToken"),
                                          ("VideoAnalyticsConfigurationToken", "VideoAnalyticsToken"),
                                          ("Rule", "MyMotionDetectorRule")),
                 topic="tns1:RuleEngine/CellMotionDetector/Motion",
                 utc="2024-03-01T12:34:56Z",
                 wsnt="wsnt", tt="tt", topic_ws=""):
    src = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source_items)
    data = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data_items)
    return (
        f'<{wsnt}:NotificationMessage xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}" xmlns:tns1="{TNS1}">'
        f'<{wsnt}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f'{topic_ws}{topic}{topic_ws}</{wsnt}:Topic>'
        f'<{wsnt}:Message>'
        f'<{tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f'<{tt}:Source>{src}</{tt}:Source>'
        f'<{tt}:Data>{data}</{tt}:Data>'
        f'</{tt}:Message>'
        f'</{wsnt}:Message>'
        f'</{wsnt}:NotificationMessage>'
    )


def in_soap(inner):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<env:Envelope xmlns:env="{SOAP}" xmlns:wsa="{WSA}">'
        f'<env:Header><wsa:Action>{WSNT}/NotificationConsumer/Notify</wsa:Action></env:Header>'
        f'<env:Body><wsnt:Notify xmlns:wsnt="{WSNT}">{inner}</wsnt:Notify></env:Body>'
        f'</env:Envelope>'
    )


DEFAULT_SOURCE = {"VideoSourceConfigurationToken": "VideoSourceToken",
                  "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
                  "Rule": "MyMotionDetectorRule"}


def test_bare_notification_message_full_result():
    result = parse_motion_event(notification([("IsMotion", "true")]))
    assert result == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": DEFAULT_SOURCE,
        "is_motion": True,
    }


def test_wrapped_in_soap_envelope():
    result = parse_motion_event(in_soap(notification([("IsMotion", "false")])))
    assert result == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": DEFAULT_SOURCE,
        "is_motion": False,
    }


def test_result_has_exactly_the_specified_keys_and_types():
    result = parse_motion_event(notification([("IsMotion", "true")]))
    assert set(result) == {"topic", "utc_time", "source", "is_motion"}
    assert isinstance(result["topic"], str)
    assert isinstance(result["utc_time"], str)
    assert isinstance(result["source"], dict)
    assert result["is_motion"] is True


@pytest.mark.parametrize("value,expected", [
    ("true", True), ("1", True),
    ("false", False), ("0", False), ("", False), ("yes", False),
])
def test_is_motion_value_conversion(value, expected):
    result = parse_motion_event(notification([("IsMotion", value)]))
    assert result["is_motion"] is expected


@pytest.mark.parametrize("value,expected", [("true", True), ("1", True), ("false", False)])
def test_state_item_is_used_for_motion_alarm_topic(value, expected):
    xml = notification([("State", value)], source_items=[("Source", "VideoSource_1")],
                       topic="tns1:VideoSource/MotionAlarm")
    result = parse_motion_event(xml)
    assert result["is_motion"] is expected
    assert result["topic"] == "tns1:VideoSource/MotionAlarm"
    assert result["source"] == {"Source": "VideoSource_1"}


def test_other_data_items_are_ignored():
    xml = notification([("ObjectId", "1"), ("Confidence", "true"), ("IsMotion", "false")])
    assert parse_motion_event(xml)["is_motion"] is False
    xml = notification([("ObjectId", "0"), ("IsMotion", "true"), ("Extra", "false")])
    assert parse_motion_event(xml)["is_motion"] is True


def test_source_items_do_not_feed_is_motion():
    # A Source item called "State"/"IsMotion" must not be mistaken for the Data item.
    xml = notification([("IsMotion", "false")],
                       source_items=[("IsMotion", "true"), ("State", "1")])
    result = parse_motion_event(xml)
    assert result["is_motion"] is False
    assert result["source"] == {"IsMotion": "true", "State": "1"}


def test_data_items_do_not_appear_in_source():
    xml = notification([("IsMotion", "true")], source_items=[("Rule", "R1")])
    assert parse_motion_event(xml)["source"] == {"Rule": "R1"}


def test_empty_source():
    xml = notification([("IsMotion", "true")], source_items=[])
    assert parse_motion_event(xml)["source"] == {}


def test_topic_whitespace_is_stripped():
    xml = notification([("IsMotion", "true")], topic_ws="\n    ")
    assert parse_motion_event(xml)["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"


def test_utc_time_is_returned_verbatim():
    xml = notification([("IsMotion", "true")], utc="2023-11-05T23:59:59.123Z")
    assert parse_motion_event(xml)["utc_time"] == "2023-11-05T23:59:59.123Z"


@pytest.mark.parametrize("wsnt,tt", [("b2", "onvif"), ("ns0", "ns1"), ("wsnt2", "sch")])
def test_arbitrary_namespace_prefixes(wsnt, tt):
    xml = notification([("IsMotion", "true")], wsnt=wsnt, tt=tt)
    result = parse_motion_event(xml)
    assert result == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-03-01T12:34:56Z",
        "source": DEFAULT_SOURCE,
        "is_motion": True,
    }


def test_arbitrary_prefixes_inside_soap_envelope():
    xml = in_soap(notification([("State", "1")], wsnt="a", tt="b"))
    result = parse_motion_event(xml)
    assert result["is_motion"] is True
    assert result["source"] == DEFAULT_SOURCE


def test_default_namespaces_without_prefixes():
    xml = (
        f'<NotificationMessage xmlns="{WSNT}">'
        f'<Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f'tns1:RuleEngine/CellMotionDetector/Motion</Topic>'
        f'<Message>'
        f'<Message xmlns="{TT}" UtcTime="2024-01-01T00:00:00Z">'
        f'<Source><SimpleItem Name="Rule" Value="R"/></Source>'
        f'<Data><SimpleItem Name="IsMotion" Value="1"/></Data>'
        f'</Message></Message></NotificationMessage>'
    )
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-01-01T00:00:00Z",
        "source": {"Rule": "R"},
        "is_motion": True,
    }


def test_realistic_camera_payload_with_whitespace_and_extra_elements():
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<SOAP-ENV:Envelope xmlns:SOAP-ENV="{SOAP}" xmlns:wsa5="{WSA}"
    xmlns:tt="{TT}" xmlns:wsnt="{WSNT}" xmlns:tns1="{TNS1}">
  <SOAP-ENV:Header>
    <wsa5:Action>{WSNT}/NotificationConsumer/Notify</wsa5:Action>
  </SOAP-ENV:Header>
  <SOAP-ENV:Body>
    <wsnt:Notify>
      <wsnt:NotificationMessage>
        <wsnt:SubscriptionReference>
          <wsa5:Address>http://192.0.2.10/onvif/Events/Subscription?Idx=0</wsa5:Address>
        </wsnt:SubscriptionReference>
        <wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
          tns1:RuleEngine/CellMotionDetector/Motion
        </wsnt:Topic>
        <wsnt:ProducerReference>
          <wsa5:Address>http://192.0.2.10/onvif/Events</wsa5:Address>
        </wsnt:ProducerReference>
        <wsnt:Message>
          <tt:Message UtcTime="2024-06-15T08:00:01Z" PropertyOperation="Changed">
            <tt:Source>
              <tt:SimpleItem Name="VideoSourceConfigurationToken" Value="00000"/>
              <tt:SimpleItem Name="VideoAnalyticsConfigurationToken" Value="00000"/>
              <tt:SimpleItem Name="Rule" Value="00000"/>
            </tt:Source>
            <tt:Key></tt:Key>
            <tt:Data>
              <tt:SimpleItem Name="IsMotion" Value="true"/>
            </tt:Data>
          </tt:Message>
        </wsnt:Message>
      </wsnt:NotificationMessage>
    </wsnt:Notify>
  </SOAP-ENV:Body>
</SOAP-ENV:Envelope>"""
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-06-15T08:00:01Z",
        "source": {"VideoSourceConfigurationToken": "00000",
                   "VideoAnalyticsConfigurationToken": "00000",
                   "Rule": "00000"},
        "is_motion": True,
    }
