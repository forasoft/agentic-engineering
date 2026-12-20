import pytest

from onvif_event import parse_motion_event

SOAP_NOTIFY = """<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2"
              xmlns:tns1="http://www.onvif.org/ver10/topics"
              xmlns:tt="http://www.onvif.org/ver10/schema">
  <env:Body>
    <wsnt:Notify>
      <wsnt:NotificationMessage>
        <wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
          tns1:RuleEngine/CellMotionDetector/Motion
        </wsnt:Topic>
        <wsnt:Message>
          <tt:Message UtcTime="2024-05-01T12:34:56.789Z" PropertyOperation="Changed">
            <tt:Source>
              <tt:SimpleItem Name="VideoSourceConfigurationToken" Value="VideoSourceToken"/>
              <tt:SimpleItem Name="VideoAnalyticsConfigurationToken" Value="VideoAnalyticsToken"/>
              <tt:SimpleItem Name="Rule" Value="MyMotionDetectorRule"/>
            </tt:Source>
            <tt:Data>
              <tt:SimpleItem Name="IsMotion" Value="true"/>
            </tt:Data>
          </tt:Message>
        </wsnt:Message>
      </wsnt:NotificationMessage>
    </wsnt:Notify>
  </env:Body>
</env:Envelope>
"""

BARE_MESSAGE = """<wsnt:NotificationMessage xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2"
    xmlns:tt="http://www.onvif.org/ver10/schema" xmlns:tns1="http://www.onvif.org/ver10/topics">
  <wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">tns1:VideoSource/MotionAlarm</wsnt:Topic>
  <wsnt:Message>
    <tt:Message UtcTime="2024-01-02T03:04:05Z" PropertyOperation="Initialized">
      <tt:Source><tt:SimpleItem Name="Source" Value="VideoSource_1"/></tt:Source>
      <tt:Data><tt:SimpleItem Name="State" Value="%s"/></tt:Data>
    </tt:Message>
  </wsnt:Message>
</wsnt:NotificationMessage>"""


def test_soap_wrapped_cell_motion():
    assert parse_motion_event(SOAP_NOTIFY) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56.789Z",
        "source": {
            "VideoSourceConfigurationToken": "VideoSourceToken",
            "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
            "Rule": "MyMotionDetectorRule",
        },
        "is_motion": True,
    }


def test_bare_notification_message_with_state_item():
    res = parse_motion_event(BARE_MESSAGE % "true")
    assert res == {
        "topic": "tns1:VideoSource/MotionAlarm",
        "utc_time": "2024-01-02T03:04:05Z",
        "source": {"Source": "VideoSource_1"},
        "is_motion": True,
    }


@pytest.mark.parametrize(
    "value,expected",
    [("true", True), ("1", True), ("false", False), ("0", False), ("", False), ("yes", False), ("on", False)],
)
def test_is_motion_conversion(value, expected):
    assert parse_motion_event(BARE_MESSAGE % value)["is_motion"] is expected


def test_is_motion_false_in_soap_message():
    assert parse_motion_event(SOAP_NOTIFY.replace('Value="true"', 'Value="false"'))["is_motion"] is False


def test_custom_prefixes_are_matched_by_namespace():
    xml = (
        SOAP_NOTIFY.replace("wsnt:", "b2:").replace("xmlns:wsnt", "xmlns:b2")
        .replace("tt:", "onvif:").replace("xmlns:tt", "xmlns:onvif")
        .replace("env:", "s:").replace("xmlns:env", "xmlns:s")
    )
    assert "tt:" not in xml and "wsnt:" not in xml
    assert parse_motion_event(xml) == parse_motion_event(SOAP_NOTIFY)


def test_default_namespaces_without_prefixes():
    xml = """<NotificationMessage xmlns="http://docs.oasis-open.org/wsn/b-2">
      <Topic>tns1:RuleEngine/CellMotionDetector/Motion</Topic>
      <Message>
        <Message xmlns="http://www.onvif.org/ver10/schema" UtcTime="2024-06-01T00:00:00Z">
          <Source><SimpleItem Name="Rule" Value="R1"/></Source>
          <Data><SimpleItem Name="IsMotion" Value="1"/></Data>
        </Message>
      </Message>
    </NotificationMessage>"""
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-06-01T00:00:00Z",
        "source": {"Rule": "R1"},
        "is_motion": True,
    }


def test_data_items_are_not_mixed_into_source():
    res = parse_motion_event(SOAP_NOTIFY)
    assert "IsMotion" not in res["source"]


def test_other_data_items_are_ignored():
    xml = SOAP_NOTIFY.replace(
        '<tt:SimpleItem Name="IsMotion" Value="true"/>',
        '<tt:SimpleItem Name="Confidence" Value="1"/><tt:SimpleItem Name="IsMotion" Value="false"/>',
    )
    assert parse_motion_event(xml)["is_motion"] is False


def test_source_item_named_state_does_not_drive_is_motion():
    xml = (BARE_MESSAGE % "false").replace(
        '<tt:SimpleItem Name="Source" Value="VideoSource_1"/>',
        '<tt:SimpleItem Name="State" Value="true"/>',
    )
    res = parse_motion_event(xml)
    assert res["is_motion"] is False
    assert res["source"] == {"State": "true"}


def test_missing_data_means_no_motion():
    xml = SOAP_NOTIFY.replace('<tt:SimpleItem Name="IsMotion" Value="true"/>', "")
    assert parse_motion_event(xml)["is_motion"] is False


def test_empty_source():
    xml = (BARE_MESSAGE % "1").replace('<tt:SimpleItem Name="Source" Value="VideoSource_1"/>', "")
    assert parse_motion_event(xml)["source"] == {}


def test_topic_whitespace_stripped():
    assert parse_motion_event(SOAP_NOTIFY)["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"


def test_result_types():
    res = parse_motion_event(SOAP_NOTIFY)
    assert set(res) == {"topic", "utc_time", "source", "is_motion"}
    assert isinstance(res["topic"], str)
    assert isinstance(res["utc_time"], str)
    assert isinstance(res["source"], dict)
    assert isinstance(res["is_motion"], bool)


def test_invalid_xml_raises_value_error():
    with pytest.raises(ValueError):
        parse_motion_event("<wsnt:NotificationMessage")
