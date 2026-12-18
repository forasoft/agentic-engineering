import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

MSG = """<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
 xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2" xmlns:tns1="http://www.onvif.org/ver10/topics"
 xmlns:tt="http://www.onvif.org/ver10/schema"><env:Body><wsnt:Notify><wsnt:NotificationMessage>
<wsnt:Topic Dialect="http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet">
 tns1:RuleEngine/CellMotionDetector/Motion </wsnt:Topic>
<wsnt:Message><tt:Message UtcTime="2026-12-18T09:41:07Z" PropertyOperation="Changed">
<tt:Source>
 <tt:SimpleItem Name="VideoSourceConfigurationToken" Value="VideoSourceToken"/>
 <tt:SimpleItem Name="VideoAnalyticsConfigurationToken" Value="VideoAnalyticsToken"/>
 <tt:SimpleItem Name="Rule" Value="MyMotionDetectorRule"/>
</tt:Source>
<tt:Data><tt:SimpleItem Name="IsMotion" Value="true"/></tt:Data>
</tt:Message></wsnt:Message></wsnt:NotificationMessage></wsnt:Notify></env:Body></env:Envelope>"""

# same message, different prefixes, no envelope, State instead of IsMotion
MSG2 = """<b:NotificationMessage xmlns:b="http://docs.oasis-open.org/wsn/b-2" xmlns:s="http://www.onvif.org/ver10/schema">
<b:Topic>tns1:VideoSource/MotionAlarm</b:Topic>
<b:Message><s:Message UtcTime="2026-12-18T10:00:00.123Z">
<s:Source><s:SimpleItem Name="Source" Value="vs-1"/></s:Source>
<s:Data><s:SimpleItem Name="State" Value="false"/></s:Data>
</s:Message></b:Message></b:NotificationMessage>"""

MSG3 = MSG2.replace('Name="State" Value="false"', 'Name="State" Value="1"')


def cases(f):
    eq(f(MSG), {"topic": "tns1:RuleEngine/CellMotionDetector/Motion", "utc_time": "2026-12-18T09:41:07Z",
                "source": {"VideoSourceConfigurationToken": "VideoSourceToken",
                           "VideoAnalyticsConfigurationToken": "VideoAnalyticsToken", "Rule": "MyMotionDetectorRule"},
                "is_motion": True}, "Envelope with tt: prefix")
    eq(f(MSG2), {"topic": "tns1:VideoSource/MotionAlarm", "utc_time": "2026-12-18T10:00:00.123Z",
                 "source": {"Source": "vs-1"}, "is_motion": False}, "other prefixes, State=false")
    eq(f(MSG3)["is_motion"], True, "State=1 means motion")


main("parse_motion_event", cases)
