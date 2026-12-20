"""Parse an ONVIF motion event notification."""
import xml.etree.ElementTree as ET

WSNT_NS = "http://docs.oasis-open.org/wsn/b-2"
TT_NS = "http://www.onvif.org/ver10/schema"


def _split(tag):
    if isinstance(tag, str) and tag.startswith("{"):
        ns, _, local = tag[1:].partition("}")
        return ns, local
    return None, tag


def _local(el):
    return _split(el.tag)[1]


def _find_first(root, local, ns=None, pred=None):
    """First descendant-or-self with this local name, preferring namespace `ns`."""
    fallback = None
    for el in root.iter():
        el_ns, el_local = _split(el.tag)
        if el_local != local or (pred is not None and not pred(el)):
            continue
        if ns is None or el_ns == ns:
            return el
        if fallback is None:
            fallback = el
    return fallback


def _simple_items(parent):
    items = {}
    if parent is None:
        return items
    for el in parent.iter():
        if _local(el) == "SimpleItem" and "Name" in el.attrib:
            items[el.attrib["Name"]] = el.attrib.get("Value", "")
    return items


def parse_motion_event(xml: str) -> dict:
    """Return {"topic", "utc_time", "source", "is_motion"} for one notification."""
    root = ET.fromstring(xml)
    notification = _find_first(root, "NotificationMessage", WSNT_NS)
    if notification is None:
        notification = root

    topic_el = _find_first(notification, "Topic", WSNT_NS)
    topic = (topic_el.text or "").strip() if topic_el is not None else ""

    message = _find_first(notification, "Message", TT_NS, pred=lambda e: "UtcTime" in e.attrib)
    if message is None:
        message = _find_first(notification, "Message", TT_NS)
    utc_time = message.attrib.get("UtcTime", "") if message is not None else ""

    scope = message if message is not None else notification
    source = _simple_items(_find_first(scope, "Source", TT_NS))
    data = _simple_items(_find_first(scope, "Data", TT_NS))

    raw = data.get("IsMotion", data.get("State"))
    is_motion = raw is not None and raw.strip().lower() in ("true", "1")

    return {"topic": topic, "utc_time": utc_time, "source": source, "is_motion": is_motion}
