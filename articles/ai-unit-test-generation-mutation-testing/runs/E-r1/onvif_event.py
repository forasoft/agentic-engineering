"""Parse an ONVIF WS-BaseNotification motion event."""

import xml.etree.ElementTree as ET

__all__ = ["parse_motion_event"]

ONVIF_SCHEMA_NS = "http://www.onvif.org/ver10/schema"
_MOTION_NAMES = ("IsMotion", "State")


def _local(tag) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _ns(tag) -> str:
    if isinstance(tag, str) and tag.startswith("{"):
        return tag[1:].split("}", 1)[0]
    return ""


def _find_first(root, local, pred=None):
    for el in root.iter():
        if _local(el.tag) == local and (pred is None or pred(el)):
            return el
    return None


def _is_tt_message(el) -> bool:
    # wsnt:Message wraps tt:Message; the ONVIF one carries UtcTime.
    return _ns(el.tag) == ONVIF_SCHEMA_NS or "UtcTime" in el.attrib


def _simple_items(parent):
    items = {}
    if parent is None:
        return items
    for el in parent.iter():
        if _local(el.tag) == "SimpleItem":
            name = el.attrib.get("Name")
            if name is not None:
                items[name] = el.attrib.get("Value", "")
    return items


def parse_motion_event(xml: str) -> dict:
    """Return {"topic", "utc_time", "source", "is_motion"}.

    Raises ValueError if the XML is malformed or has no tt:Message element.
    Missing topic/UtcTime yield ""; a missing motion item yields False.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ValueError("malformed XML: %s" % exc) from exc

    topic_el = _find_first(root, "Topic")
    topic = (topic_el.text or "").strip() if topic_el is not None else ""

    msg = _find_first(root, "Message", _is_tt_message)
    if msg is None:
        raise ValueError("no tt:Message element found")
    utc_time = msg.attrib.get("UtcTime", "")

    source = _simple_items(_find_first(msg, "Source"))
    data = _simple_items(_find_first(msg, "Data"))

    is_motion = False
    for name in _MOTION_NAMES:
        if name in data:
            is_motion = data[name].strip().lower() in ("true", "1")
            break

    return {"topic": topic, "utc_time": utc_time, "source": source, "is_motion": is_motion}
