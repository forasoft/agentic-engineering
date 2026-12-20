"""Unit tests for onvif_event.parse_motion_event (see spec/onvif_event.md)."""
import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"
SOAP = "http://www.w3.org/2003/05/soap-envelope"
WSA = "http://www.w3.org/2005/08/addressing"


def notification(
    *,
    wsnt="wsnt",
    tt="tt",
    topic="tns1:RuleEngine/CellMotionDetector/Motion",
    topic_ws="",
    utc="2024-05-01T12:34:56Z",
    source_items=(("VideoSourceConfigurationToken", "VideoSourceToken"),
                  ("VideoAnalyticsConfigurationToken", "VideoAnalyticsToken"),
                  ("Rule", "MyMotionDetectorRule")),
    data_items=(("IsMotion", "true"),),
    declare_ns=True,
):
    """Build a wsnt:NotificationMessage with configurable prefixes."""
    wp = f"{wsnt}:" if wsnt else ""
    tp = f"{tt}:" if tt else ""
    ns = ""
    if declare_ns:
        ns_wsnt = f' xmlns:{wsnt}="{WSNT}"' if wsnt else f' xmlns="{WSNT}"'
        ns = f'{ns_wsnt} xmlns:tns1="{TNS1}"'
    tt_decl = f' xmlns:{tt}="{TT}"' if tt else f' xmlns="{TT}"'
    src = "".join(f'<{tp}SimpleItem Name="{n}" Value="{v}"/>' for n, v in source_items)
    dat = "".join(f'<{tp}SimpleItem Name="{n}" Value="{v}"/>' for n, v in data_items)
    return (
        f"<{wp}NotificationMessage{ns}>"
        f'<{wp}Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">'
        f"{topic_ws}{topic}{topic_ws}</{wp}Topic>"
        f"<{wp}Message>"
        f'<{tp}Message{tt_decl} UtcTime="{utc}" PropertyOperation="Changed">'
        f"<{tp}Source>{src}</{tp}Source>"
        f"<{tp}Data>{dat}</{tp}Data>"
        f"</{tp}Message>"
        f"</{wp}Message>"
        f"</{wp}NotificationMessage>"
    )


def soap_wrap(inner, env="s"):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<{env}:Envelope xmlns:{env}="{SOAP}" xmlns:wsa="{WSA}">'
        f"<{env}:Header><wsa:Action>"
        f"http://docs.oasis-open.org/wsn/bw-2/NotificationConsumer/Notify"
        f"</wsa:Action></{env}:Header>"
        f"<{env}:Body>"
        f'<wsnt:Notify xmlns:wsnt="{WSNT}">{inner}</wsnt:Notify>'
        f"</{env}:Body></{env}:Envelope>"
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
    xml = soap_wrap(notification(declare_ns=False))
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_soap_envelope_with_soap11_namespace_and_other_prefix():
    xml = soap_wrap(notification(declare_ns=False)).replace(SOAP, "http://schemas.xmlsoap.org/soap/envelope/")
    xml = xml.replace("<s:", "<SOAP-ENV:").replace("</s:", "</SOAP-ENV:").replace("xmlns:s=", "xmlns:SOAP-ENV=")
    assert parse_motion_event(xml)["is_motion"] is True


def test_xml_declaration_on_bare_message():
    xml = '<?xml version="1.0" encoding="UTF-8"?>' + notification()
    assert parse_motion_event(xml)["utc_time"] == "2024-05-01T12:34:56Z"


def test_return_types():
    r = parse_motion_event(notification())
    assert set(r) == {"topic", "utc_time", "source", "is_motion"}
    assert isinstance(r["topic"], str)
    assert isinstance(r["utc_time"], str)
    assert isinstance(r["source"], dict)
    assert type(r["is_motion"]) is bool


# ---------------------------------------------------------------- topic

def test_topic_is_stripped():
    xml = notification(topic_ws="\n      ")
    assert parse_motion_event(xml)["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"


def test_topic_other_motion_topic():
    xml = notification(topic="tns1:VideoSource/MotionAlarm", data_items=(("State", "true"),))
    r = parse_motion_event(xml)
    assert r["topic"] == "tns1:VideoSource/MotionAlarm"
    assert r["is_motion"] is True


# ---------------------------------------------------------------- utc_time

def test_utc_time_returned_verbatim():
    xml = notification(utc="2023-12-31T23:59:59.123Z")
    assert parse_motion_event(xml)["utc_time"] == "2023-12-31T23:59:59.123Z"


# ---------------------------------------------------------------- source

def test_source_single_item():
    xml = notification(source_items=(("InputToken", "VS_1"),))
    assert parse_motion_event(xml)["source"] == {"InputToken": "VS_1"}


def test_source_empty():
    xml = notification(source_items=())
    assert parse_motion_event(xml)["source"] == {}


def test_data_items_do_not_leak_into_source():
    xml = notification(
        source_items=(("Source", "1"),),
        data_items=(("IsMotion", "false"), ("Extra", "x")),
    )
    assert parse_motion_event(xml)["source"] == {"Source": "1"}


# ---------------------------------------------------------------- is_motion

@pytest.mark.parametrize("name", ["IsMotion", "State"])
@pytest.mark.parametrize(
    "value, expected",
    [("true", True), ("1", True), ("false", False), ("0", False), ("", False), ("no", False)],
)
def test_is_motion_conversion(name, value, expected):
    xml = notification(data_items=((name, value),))
    assert parse_motion_event(xml)["is_motion"] is expected


def test_is_motion_picks_named_item_among_others():
    xml = notification(data_items=(("Level", "1"), ("IsMotion", "false"), ("Region", "1")))
    assert parse_motion_event(xml)["is_motion"] is False
    xml = notification(data_items=(("Level", "0"), ("State", "true")))
    assert parse_motion_event(xml)["is_motion"] is True


def test_is_motion_ignores_source_item_named_state():
    xml = notification(source_items=(("State", "true"),), data_items=(("IsMotion", "false"),))
    r = parse_motion_event(xml)
    assert r["is_motion"] is False
    assert r["source"] == {"State": "true"}


# ---------------------------------------------------------------- namespace prefixes

@pytest.mark.parametrize(
    "wsnt, tt",
    [
        ("wsnt", "tt"),
        ("ns1", "ns2"),
        ("b2", "onvif"),
        ("wsnt", "tt5"),
        ("tt", "wsnt"),  # prefixes swapped relative to usual meaning
    ],
)
def test_prefixes_do_not_matter(wsnt, tt):
    r = parse_motion_event(notification(wsnt=wsnt, tt=tt, data_items=(("IsMotion", "1"),)))
    assert r == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-05-01T12:34:56Z",
        "source": EXPECTED_SOURCE,
        "is_motion": True,
    }


def test_default_namespace_for_onvif_schema_elements():
    r = parse_motion_event(notification(tt=None, data_items=(("State", "true"),)))
    assert r["source"] == EXPECTED_SOURCE
    assert r["is_motion"] is True
    assert r["utc_time"] == "2024-05-01T12:34:56Z"


def test_default_namespace_for_wsnt_elements():
    r = parse_motion_event(notification(wsnt=None))
    assert r["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"
    assert r["is_motion"] is True


def test_pretty_printed_xml():
    xml = f"""<?xml version="1.0"?>
<n:NotificationMessage xmlns:n="{WSNT}" xmlns:tns1="{TNS1}">
  <n:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
    tns1:RuleEngine/CellMotionDetector/Motion
  </n:Topic>
  <n:Message>
    <o:Message xmlns:o="{TT}" UtcTime="2024-01-02T03:04:05Z" PropertyOperation="Initialized">
      <o:Source>
        <o:SimpleItem Name="VideoSourceConfigurationToken" Value="00000"/>
        <o:SimpleItem Name="Rule" Value="MotionRule"/>
      </o:Source>
      <o:Data>
        <o:SimpleItem Name="IsMotion" Value="false"/>
      </o:Data>
    </o:Message>
  </n:Message>
</n:NotificationMessage>
"""
    assert parse_motion_event(xml) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2024-01-02T03:04:05Z",
        "source": {"VideoSourceConfigurationToken": "00000", "Rule": "MotionRule"},
        "is_motion": False,
    }
