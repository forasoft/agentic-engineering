import pytest

from onvif_event import parse_motion_event

WSNT = "http://docs.oasis-open.org/wsn/b-2"
TT = "http://www.onvif.org/ver10/schema"
WSA = "http://www.w3.org/2005/08/addressing"
TOPIC = "tns1:RuleEngine/CellMotionDetector/Motion"
TIME = "2024-05-01T12:34:56.789Z"


def message(wsnt="wsnt", tt="tt", topic=TOPIC, utc=TIME,
            source=(("VideoSourceConfigurationToken", "vsc1"),
                    ("VideoAnalyticsConfigurationToken", "vac1"),
                    ("Rule", "MyMotionDetectorRule")),
            data=(("IsMotion", "true"),),
            declare=True, extra_data=""):
    src = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in source)
    dat = "".join(f'<{tt}:SimpleItem Name="{n}" Value="{v}"/>' for n, v in data)
    ns = f'xmlns:{wsnt}="{WSNT}" xmlns:{tt}="{TT}" xmlns:tns1="http://www.onvif.org/ver10/topics"' if declare else ""
    return (
        f"<{wsnt}:NotificationMessage {ns}>"
        f'<{wsnt}:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">{topic}</{wsnt}:Topic>'
        f"<{wsnt}:Message>"
        f'<{tt}:Message UtcTime="{utc}" PropertyOperation="Changed">'
        f"<{tt}:Source>{src}</{tt}:Source>"
        f"<{tt}:Data>{dat}{extra_data}</{tt}:Data>"
        f"</{tt}:Message></{wsnt}:Message></{wsnt}:NotificationMessage>"
    )


def test_basic_motion_true():
    r = parse_motion_event(message())
    assert r == {
        "topic": TOPIC,
        "utc_time": TIME,
        "source": {
            "VideoSourceConfigurationToken": "vsc1",
            "VideoAnalyticsConfigurationToken": "vac1",
            "Rule": "MyMotionDetectorRule",
        },
        "is_motion": True,
    }


@pytest.mark.parametrize(
    "value,expected",
    [("true", True), ("1", True), ("false", False), ("0", False),
     ("", False), ("yes", False), ("garbage", False)],
)
def test_is_motion_conversion(value, expected):
    r = parse_motion_event(message(data=(("IsMotion", value),)))
    assert r["is_motion"] is expected


@pytest.mark.parametrize("value,expected", [("true", True), ("1", True), ("false", False), ("0", False)])
def test_state_item_name_also_supported(value, expected):
    r = parse_motion_event(message(data=(("State", value),)))
    assert r["is_motion"] is expected


def test_is_motion_is_real_bool():
    assert type(parse_motion_event(message())["is_motion"]) is bool


def test_other_data_items_ignored_when_picking_motion():
    r = parse_motion_event(message(data=(("Confidence", "1"), ("IsMotion", "false"), ("Other", "true"))))
    assert r["is_motion"] is False


def test_topic_is_stripped():
    r = parse_motion_event(message(topic="\n   " + TOPIC + "  \n"))
    assert r["topic"] == TOPIC


def test_source_empty():
    assert parse_motion_event(message(source=()))["source"] == {}


def test_source_does_not_include_data_items():
    r = parse_motion_event(message(source=(("A", "1"),), data=(("IsMotion", "true"),)))
    assert r["source"] == {"A": "1"}


@pytest.mark.parametrize("wsnt,tt", [("wsnt", "tt"), ("ns1", "ns2"), ("a", "b"), ("n", "t")])
def test_prefixes_do_not_matter(wsnt, tt):
    r = parse_motion_event(message(wsnt=wsnt, tt=tt))
    assert r["topic"] == TOPIC
    assert r["utc_time"] == TIME
    assert r["source"]["Rule"] == "MyMotionDetectorRule"
    assert r["is_motion"] is True


def test_default_namespace_without_prefix():
    xml = (
        f'<NotificationMessage xmlns="{WSNT}" xmlns:tt="{TT}">'
        f"<Topic>{TOPIC}</Topic><Message>"
        f'<tt:Message UtcTime="{TIME}"><tt:Source><tt:SimpleItem Name="Rule" Value="r"/></tt:Source>'
        f'<tt:Data><tt:SimpleItem Name="IsMotion" Value="1"/></tt:Data></tt:Message>'
        f"</Message></NotificationMessage>"
    )
    r = parse_motion_event(xml)
    assert r["topic"] == TOPIC and r["utc_time"] == TIME
    assert r["source"] == {"Rule": "r"} and r["is_motion"] is True


def test_soap_envelope_wrapped():
    inner = message(declare=True)
    xml = (
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
        f'<s:Header><a:Action xmlns:a="{WSA}">Notify</a:Action></s:Header>'
        f'<s:Body><wsnt:Notify xmlns:wsnt="{WSNT}">{inner}</wsnt:Notify></s:Body>'
        "</s:Envelope>"
    )
    r = parse_motion_event(xml)
    assert r["topic"] == TOPIC
    assert r["utc_time"] == TIME
    assert r["is_motion"] is True
    assert r["source"]["VideoSourceConfigurationToken"] == "vsc1"


def test_soap_envelope_with_declarations_on_root_only():
    xml = (
        f'<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:wsnt="{WSNT}" xmlns:tt="{TT}">'
        "<s:Body><wsnt:Notify>"
        + message(declare=False)
        + "</wsnt:Notify></s:Body></s:Envelope>"
    )
    r = parse_motion_event(xml)
    assert r["is_motion"] is True and r["utc_time"] == TIME


def test_state_false_event():
    r = parse_motion_event(message(data=(("State", "false"),), utc="2025-01-01T00:00:00Z"))
    assert r["is_motion"] is False
    assert r["utc_time"] == "2025-01-01T00:00:00Z"


def test_utc_time_returned_verbatim_as_str():
    r = parse_motion_event(message(utc="2024-05-01T12:34:56Z"))
    assert r["utc_time"] == "2024-05-01T12:34:56Z"
    assert isinstance(r["utc_time"], str)


def test_result_has_exact_keys():
    assert set(parse_motion_event(message())) == {"topic", "utc_time", "source", "is_motion"}
