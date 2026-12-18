import re
def parse_motion_event(xml):
    topic = re.search(r"<wsnt:Topic[^>]*>(.*?)</wsnt:Topic>", xml, re.S).group(1).strip()
    t = re.search(r'<tt:Message UtcTime="([^"]+)"', xml).group(1)
    src = dict(re.findall(r'<tt:SimpleItem Name="(\w+)" Value="([^"]*)"/>', xml.split("<tt:Data>")[0]))
    return {"topic": topic, "utc_time": t, "source": src, "is_motion": 'Name="IsMotion" Value="true"' in xml}
