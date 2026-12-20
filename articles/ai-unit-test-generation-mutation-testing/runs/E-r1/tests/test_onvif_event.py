import pytest

from onvif_event import parse_motion_event

SOAP = """<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"
            xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2"
            xmlns:tns1="http://www.onvif.org/ver10/topics"
            xmlns:tt="http://www.onvif.org/ver10/schema">
  <s:Body>
    <wsnt:Notify>
      <wsnt:NotificationMessage>
        <wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
          tns1:RuleEngine/CellMotionDetector/Motion
        </wsnt:Topic>
        <wsnt:Message>
          <tt:Message UtcTime="2024-05-01T12:34:56Z" PropertyOperation="Changed">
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
  </s:Body>
</s:Envelope>"""


def test_soap_wrapped_motion_event():
    assert parse_motion_event(SOAP) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": {
            "VideoSourceConfigurationToken": "VideoSourceToken",
            "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
            "Rule": "MyMotionDetectorRule",
        },
        "is_motion": True,
    }


def test_bare_notification_message_with_different_prefixes():
    xml = """<b:NotificationMessage xmlns:b="http://docs.oasis-open.org/wsn/b-2"
                 xmlns:sch="http://www.onvif.org/ver10/schema">
      <b:Topic>tns1:VideoSource/MotionAlarm</b:Topic>
      <b:Message>
        <sch:Message UtcTime="2024-01-01T00:00:00.000Z">
          <sch:Source><sch:SimpleItem Name="Source" Value="vs0"/></sch:Source>
          <sch:Data><sch:SimpleItem Name="State" Value="false"/></sch:Data>
        </sch:Message>
      </b:Message>
    </b:NotificationMessage>"""
    assert parse_motion_event(xml) == {
        "topic": "tns1:VideoSource/MotionAlarm",
        "utc_time": "2024-01-01T00:00:00.000Z",
        "source": {"Source": "vs0"},
        "is_motion": False,
    }


def test_default_namespace_instead_of_prefixes():
    xml = SOAP.replace("tt:", "").replace('xmlns:tt="', 'xmlns="')
    result = parse_motion_event(xml)
    assert result["utc_time"] == "2024-05-01T12:34:56Z"
    assert result["is_motion"] is True
    assert len(result["source"]) == 3


@pytest.mark.parametrize("value,expected", [
    ("true", True), ("1", True), ("TRUE", True), ("True", True),
    ("false", False), ("0", False), ("yes", False), ("", False),
])
def test_is_motion_conversion(value, expected):
    xml = SOAP.replace('Name="IsMotion" Value="true"', 'Name="IsMotion" Value="%s"' % value)
    assert parse_motion_event(xml)["is_motion"] is expected


def test_state_item_used_when_no_ismotion():
    xml = SOAP.replace('Name="IsMotion" Value="true"', 'Name="State" Value="1"')
    assert parse_motion_event(xml)["is_motion"] is True


def test_source_items_not_confused_with_data_items():
    # A Source item named IsMotion must not drive is_motion.
    xml = SOAP.replace('Name="Rule" Value="MyMotionDetectorRule"', 'Name="IsMotion" Value="true"')
    xml = xml.replace('<tt:SimpleItem Name="IsMotion" Value="true"/>\n            </tt:Data>',
                      '<tt:SimpleItem Name="IsMotion" Value="false"/>\n            </tt:Data>')
    result = parse_motion_event(xml)
    assert result["is_motion"] is False
    assert result["source"]["IsMotion"] == "true"


def test_missing_motion_item_is_false():
    xml = SOAP.replace('<tt:SimpleItem Name="IsMotion" Value="true"/>', "")
    assert parse_motion_event(xml)["is_motion"] is False


def test_missing_source_gives_empty_dict():
    start, end = SOAP.index("<tt:Source>"), SOAP.index("</tt:Source>") + len("</tt:Source>")
    assert parse_motion_event(SOAP[:start] + SOAP[end:])["source"] == {}


def test_malformed_xml_raises_value_error():
    with pytest.raises(ValueError):
        parse_motion_event("<not xml")
