"""Parse an ONVIF motion event notification (WS-BaseNotification)."""

import xml.etree.ElementTree as ET

TT_NS = "http://www.onvif.org/ver10/schema"
WSNT_NS = "http://docs.oasis-open.org/wsn/b-2"


def _split(tag):
    if isinstance(tag, str) and tag.startswith("{"):
        ns, _, local = tag[1:].partition("}")
        return ns, local
    return None, tag


def _local(el):
    return _split(el.tag)[1]


def _find_first(root, local, ns=None):
    for el in root.iter():
        el_ns, el_local = _split(el.tag)
        if el_local == local and (ns is None or el_ns == ns):
            return el
    return None


def _attr(el, name):
    """Attribute by local name, whether or not it is namespace-qualified."""
    if name in el.attrib:
        return el.attrib[name]
    for key, value in el.attrib.items():
        if _split(key)[1] == name:
            return value
    return None


def _simple_items(parent):
    items = []
    if parent is None:
        return items
    for el in parent.iter():
        if _local(el) == "SimpleItem":
            items.append((_attr(el, "Name"), _attr(el, "Value")))
    return items


def _find_tt_message(root):
    # Prefer the ONVIF-schema Message; fall back to any "Message" element that
    # carries a UtcTime attribute (the wsnt:Message wrapper never does).
    msg = _find_first(root, "Message", TT_NS)
    if msg is not None:
        return msg
    for el in root.iter():
        if _local(el) == "Message" and _attr(el, "UtcTime") is not None:
            return el
    return None


def parse_motion_event(xml):
    """Return {"topic", "utc_time", "source", "is_motion"} for one notification.

    Missing pieces degrade gracefully: topic "" / utc_time None / source {} /
    is_motion False. Malformed XML raises ValueError.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ValueError("invalid XML: %s" % exc) from exc

    notification = _find_first(root, "NotificationMessage")
    if notification is None:
        notification = root

    topic_el = _find_first(notification, "Topic")
    topic = "".join(topic_el.itertext()).strip() if topic_el is not None else ""

    message = _find_tt_message(notification)
    utc_time = _attr(message, "UtcTime") if message is not None else None

    source = {}
    data = None
    if message is not None:
        for name, value in _simple_items(_find_first(message, "Source")):
            if name is not None:
                source[name] = value
        data = _find_first(message, "Data")

    is_motion = False
    for name, value in _simple_items(data):
        if name in ("IsMotion", "State"):
            is_motion = (value or "").strip().lower() in ("true", "1")
            break

    return {"topic": topic, "utc_time": utc_time, "source": source, "is_motion": is_motion}
