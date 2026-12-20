import xml.etree.ElementTree as ET

import pytest

from onvif_event import parse_motion_event

SOAP_EVENT = """<?xml version="1.0" encoding="UTF-8"?>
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
</env:Envelope>"""


def bare_message(data_name="State", value="true", wsnt="wsnt", tt="tt", source_items=None):
    source_items = source_items if source_items is not None else {"Source": "000"}
    src = "".join(f'<{tt}:SimpleItem Name="{k}" Value="{v}"/>' for k, v in source_items.items())
    return f"""<{wsnt}:NotificationMessage xmlns:{wsnt}="http://docs.oasis-open.org/wsn/b-2"
        xmlns:{tt}="http://www.onvif.org/ver10/schema">
      <{wsnt}:Topic Dialect="x">tns1:VideoSource/MotionAlarm</{wsnt}:Topic>
      <{wsnt}:Message>
        <{tt}:Message UtcTime="2023-01-02T03:04:05Z">
          <{tt}:Source>{src}</{tt}:Source>
          <{tt}:Data><{tt}:SimpleItem Name="{data_name}" Value="{value}"/></{tt}:Data>
        </{tt}:Message>
      </{wsnt}:Message>
    </{wsnt}:NotificationMessage>"""


def test_soap_wrapped_cell_motion_event():
    assert parse_motion_event(SOAP_EVENT) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56.789Z",
        "source": {
            "VideoSourceConfigurationToken": "VideoSourceToken",
            "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
            "Rule": "MyMotionDetectorRule",
        },
        "is_motion": True,
    }


def test_bare_notification_message_with_state():
    result = parse_motion_event(bare_message())
    assert result == {
        "topic": "tns1:VideoSource/MotionAlarm",
        "utc_time": "2023-01-02T03:04:05Z",
        "source": {"Source": "000"},
        "is_motion": True,
    }


@pytest.mark.parametrize("value,expected", [
    ("true", True), ("1", True),
    ("false", False), ("0", False), ("", False), ("yes", False),
])
@pytest.mark.parametrize("name", ["IsMotion", "State"])
def test_is_motion_values(name, value, expected):
    assert parse_motion_event(bare_message(data_name=name, value=value))["is_motion"] is expected


def test_unrelated_data_item_is_not_motion():
    assert parse_motion_event(bare_message(data_name="Other", value="true"))["is_motion"] is False


@pytest.mark.parametrize("wsnt,tt", [("ns0", "ns1"), ("b2", "onvif"), ("a", "b")])
def test_prefixes_do_not_matter(wsnt, tt):
    assert parse_motion_event(bare_message(wsnt=wsnt, tt=tt)) == parse_motion_event(bare_message())


def test_default_namespaces_without_prefixes():
    xml = """<NotificationMessage xmlns="http://docs.oasis-open.org/wsn/b-2">
      <Topic>tns1:VideoSource/MotionAlarm</Topic>
      <Message>
        <Message xmlns="http://www.onvif.org/ver10/schema" UtcTime="2020-01-01T00:00:00Z">
          <Source><SimpleItem Name="VideoSourceToken" Value="vs1"/></Source>
          <Data><SimpleItem Name="State" Value="false"/></Data>
        </Message>
      </Message>
    </NotificationMessage>"""
    assert parse_motion_event(xml) == {
        "topic": "tns1:VideoSource/MotionAlarm",
        "utc_time": "2020-01-01T00:00:00Z",
        "source": {"VideoSourceToken": "vs1"},
        "is_motion": False,
    }


def test_source_items_do_not_leak_into_data_and_vice_versa():
    # A Source item named "State" must not be taken as the motion flag.
    result = parse_motion_event(bare_message(data_name="State", value="false",
                                             source_items={"State": "true", "Token": "t"}))
    assert result["is_motion"] is False
    assert result["source"] == {"State": "true", "Token": "t"}


def test_multiple_source_items_and_empty_source():
    items = {f"K{i}": f"V{i}" for i in range(5)}
    assert parse_motion_event(bare_message(source_items=items))["source"] == items
    assert parse_motion_event(bare_message(source_items={}))["source"] == {}


def test_topic_whitespace_stripped():
    assert parse_motion_event(SOAP_EVENT)["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"


def test_malformed_xml_raises():
    with pytest.raises(ET.ParseError):
        parse_motion_event("<not-closed>")
