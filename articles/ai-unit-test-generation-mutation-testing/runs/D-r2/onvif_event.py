import xml.etree.ElementTree as ET
NS = {"wsnt": "http://docs.oasis-open.org/wsn/b-2", "tt": "http://www.onvif.org/ver10/schema"}
def parse_motion_event(xml):
    root = ET.fromstring(xml)
    nm = root if root.tag.endswith("NotificationMessage") else root.find(".//wsnt:NotificationMessage", NS)
    msg = nm.find(".//tt:Message", NS)
    src = {i.get("Name"): i.get("Value") for i in msg.find("tt:Source", NS)}
    data = msg.find("tt:Data", NS).find("tt:SimpleItem[@Name='IsMotion']", NS)
    return {"topic": nm.find("wsnt:Topic", NS).text.strip(), "utc_time": msg.get("UtcTime"), "source": src,
            "is_motion": data is not None and data.get("Value") == "true"}
