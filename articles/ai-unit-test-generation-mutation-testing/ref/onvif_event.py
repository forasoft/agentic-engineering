import xml.etree.ElementTree as ET


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _find(el, name):
    for e in el.iter():
        if _local(e.tag) == name:
            return e
    return None


def parse_motion_event(xml):
    root = ET.fromstring(xml)
    topic = (_find(root, "Topic").text or "").strip()
    msg = None
    for e in root.iter():
        if _local(e.tag) == "Message" and "UtcTime" in e.attrib:
            msg = e
            break
    source = {}
    src = _find(msg, "Source")
    if src is not None:
        for it in src:
            if _local(it.tag) == "SimpleItem":
                source[it.get("Name")] = it.get("Value")
    motion = False
    data = _find(msg, "Data")
    if data is not None:
        for it in data:
            if _local(it.tag) == "SimpleItem" and it.get("Name") in ("IsMotion", "State"):
                motion = (it.get("Value") or "").strip().lower() in ("true", "1")
    return {"topic": topic, "utc_time": msg.get("UtcTime"), "source": source, "is_motion": motion}
