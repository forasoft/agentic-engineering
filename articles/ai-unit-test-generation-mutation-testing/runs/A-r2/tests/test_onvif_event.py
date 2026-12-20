"""Tests for onvif_event.parse_motion_event (see spec/onvif_event.md)."""
import os
import sys
from xml.sax.saxutils import quoteattr

import pytest
from hypothesis import given, strategies as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from onvif_event import parse_motion_event  # noqa: E402

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
TNS1 = "http://www.onvif.org/ver10/topics"
SOAP = "http://www.w3.org/2003/05/soap-envelope"


def notification(
    *,
    wsnt="wsnt",
    tt="tt",
    topic="tns1:RuleEngine/CellMotionDetector/Motion",
    utc="2024-03-01T12:34:56Z",
    source=(("VideoSourceConfigurationToken", "VideoSourceToken"),
            ("VideoAnalyticsConfigurationToken", "VideoAnalyticsToken"),
            ("Rule", "MyMotionDetectorRule")),
    data=(("IsMotion", "true"),),
):
    """Build a wsnt:NotificationMessage. An empty prefix means default namespace."""
    def q(prefix, local):
        return f"{prefix}:{local}" if prefix else local

    def xmlns(prefix, uri):
        return f'xmlns:{prefix}="{uri}"' if prefix else f'xmlns="{uri}"'

    src = "".join(
        f"<{q(tt, 'SimpleItem')} Name={quoteattr(n)} Value={quoteattr(v)}/>" for n, v in source
    )
    dat = "".join(
        f"<{q(tt, 'SimpleItem')} Name={quoteattr(n)} Value={quoteattr(v)}/>" for n, v in data
    )
    # tt namespace is declared on tt:Message so that wsnt and tt can both use
    # the default namespace in different scopes.
    return (
        f"<{q(wsnt, 'NotificationMessage')} {xmlns(wsnt, WSNT)} xmlns:tns1=\"{TNS1}\">"
        f"<{q(wsnt, 'Topic')} Dialect=\"http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet\">"
        f"{topic}</{q(wsnt, 'Topic')}>"
        f"<{q(wsnt, 'Message')}>"
        f"<{q(tt, 'Message')} {xmlns(tt, TT)} UtcTime=\"{utc}\" PropertyOperation=\"Changed\">"
        f"<{q(tt, 'Source')}>{src}</{q(tt, 'Source')}>"
        f"<{q(tt, 'Data')}>{dat}</{q(tt, 'Data')}>"
        f"</{q(tt, 'Message')}>"
        f"</{q(wsnt, 'Message')}>"
        f"</{q(wsnt, 'NotificationMessage')}>"
    )


def soap_wrap(inner, wsnt="wsnt"):
    return (
        f'<s:Envelope xmlns:s="{SOAP}" xmlns:{wsnt}="{WSNT}">'
        "<s:Header/>"
        f"<s:Body><{wsnt}:Notify>{inner}</{wsnt}:Notify></s:Body>"
        "</s:Envelope>"
    )


# --- typical camera payload -------------------------------------------------

REAL_WORLD = """<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2"
    xmlns:tns1="http://www.onvif.org/ver10/topics"
    xmlns:tt="http://www.onvif.org/ver10/schema"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <env:Header>
    <wsa:Action>http://docs.oasis-open.org/wsn/bw-2/NotificationConsumer/Notify</wsa:Action>
  </env:Header>
  <env:Body>
    <wsnt:Notify>
      <wsnt:NotificationMessage>
        <wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
          tns1:RuleEngine/CellMotionDetector/Motion
        </wsnt:Topic>
        <wsnt:Message>
          <tt:Message UtcTime="2023-11-05T08:15:30.123Z" PropertyOperation="Changed">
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


def test_real_world_soap_notification():
    assert parse_motion_event(REAL_WORLD) == {
        "topic": "tns1:RuleEngine/CellMotionDetector/Motion",
        "utc_time": "2023-11-05T08:15:30.123Z",
        "source": {
            "VideoSourceConfigurationToken": "VideoSourceToken",
            "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken",
            "Rule": "MyMotionDetectorRule",
        },
        "is_motion": True,
    }


def test_bare_notification_message():
    result = parse_motion_event(notification())
    assert result["topic"] == "tns1:RuleEngine/CellMotionDetector/Motion"
    assert result["utc_time"] == "2024-03-01T12:34:56Z"
    assert result["source"]["Rule"] == "MyMotionDetectorRule"
    assert result["is_motion"] is True


def test_result_has_exactly_the_specified_keys():
    assert set(parse_motion_event(notification())) == {"topic", "utc_time", "source", "is_motion"}


def test_soap_wrapped_equals_bare():
    bare = notification()
    assert parse_motion_event(soap_wrap(bare)) == parse_motion_event(bare)


# --- topic ----------------------------------------------------------------------

def test_topic_is_stripped():
    result = parse_motion_event(notification(topic="\n   tns1:VideoSource/MotionAlarm \t\n"))
    assert result["topic"] == "tns1:VideoSource/MotionAlarm"


# --- source -----------------------------------------------------------------------

def test_empty_source_gives_empty_dict():
    assert parse_motion_event(notification(source=()))["source"] == {}


def test_single_source_item():
    result = parse_motion_event(notification(source=(("Source", "VideoSource_1"),)))
    assert result["source"] == {"Source": "VideoSource_1"}


def test_source_items_not_mixed_with_data_items():
    result = parse_motion_event(notification(data=(("IsMotion", "true"), ("Extra", "x"))))
    assert "IsMotion" not in result["source"]
    assert "Extra" not in result["source"]


# --- is_motion ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [("true", True), ("1", True), ("false", False), ("0", False), ("", False), ("yes", False)],
)
def test_is_motion_value_conversion(value, expected):
    assert parse_motion_event(notification(data=(("IsMotion", value),)))["is_motion"] is expected


@pytest.mark.parametrize(
    "value, expected",
    [("true", True), ("1", True), ("false", False), ("0", False)],
)
def test_state_item_is_used_for_motion(value, expected):
    # e.g. tns1:VideoSource/MotionAlarm uses Name="State"
    result = parse_motion_event(
        notification(topic="tns1:VideoSource/MotionAlarm", data=(("State", value),))
    )
    assert result["is_motion"] is expected


def test_motion_item_found_among_other_data_items():
    data = (("ObjectId", "1"), ("IsMotion", "true"), ("Level", "0"))
    assert parse_motion_event(notification(data=data))["is_motion"] is True


def test_other_data_items_do_not_count_as_motion():
    data = (("ObjectId", "true"), ("IsMotion", "false"))
    assert parse_motion_event(notification(data=data))["is_motion"] is False


# --- namespace prefixes -----------------------------------------------------------

@pytest.mark.parametrize(
    "wsnt, tt",
    [("wsnt", "tt"), ("ns1", "ns2"), ("b2", "onvif"), ("", "tt"), ("wsnt", "")],
)
def test_namespace_prefixes_do_not_matter(wsnt, tt):
    expected = parse_motion_event(notification())
    assert parse_motion_event(notification(wsnt=wsnt, tt=tt, data=(("IsMotion", "true"),))) == expected


@pytest.mark.parametrize("wsnt", ["wsnt", "ns3", "b"])
def test_namespace_prefixes_in_soap_wrapper(wsnt):
    xml = soap_wrap(notification(wsnt=wsnt, tt="x"), wsnt=wsnt)
    assert parse_motion_event(xml) == parse_motion_event(notification())


def test_state_item_with_custom_prefixes():
    xml = soap_wrap(notification(wsnt="n", tt="t", data=(("State", "1"),)), wsnt="n")
    assert parse_motion_event(xml)["is_motion"] is True


# --- properties ---------------------------------------------------------------------

names = st.text(alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_", min_size=1, max_size=20)
values = st.text(alphabet=st.characters(blacklist_categories=("Cs", "Cc")), max_size=30)
prefixes = st.from_regex(r"[a-z][a-z0-9]{0,5}", fullmatch=True).filter(lambda p: not p.startswith("xml"))


@given(
    source=st.dictionaries(names, values, max_size=6),
    motion=st.sampled_from(["true", "1", "false", "0"]),
    item=st.sampled_from(["IsMotion", "State"]),
    wsnt=prefixes,
    tt=prefixes,
)
def test_property_roundtrip(source, motion, item, wsnt, tt):
    if wsnt == tt:
        tt = tt + "x"
    xml = notification(wsnt=wsnt, tt=tt, source=tuple(source.items()), data=((item, motion),))
    result = parse_motion_event(xml)
    assert result["source"] == source
    assert result["is_motion"] is (motion in ("true", "1"))
