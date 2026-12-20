# Spec: module `onvif_event.py`

Import it in tests as `from onvif_event import parse_motion_event`.

Function `parse_motion_event(xml: str) -> dict` that parses one ONVIF WS-BaseNotification message (a wsnt:NotificationMessage element, possibly wrapped in a SOAP envelope) for a motion event and returns:

{"topic": str, "utc_time": str, "source": dict, "is_motion": bool}

- topic: text of wsnt:Topic, stripped.
- utc_time: the UtcTime attribute of the tt:Message element.
- source: every tt:SimpleItem inside tt:Source as {Name: Value}.
- is_motion: the SimpleItem inside tt:Data whose Name is "IsMotion" or "State", converted to bool ("true"/"1" -> True, anything else -> False).

Namespace prefixes can differ between cameras; match by namespace URI or local name, not by prefix.
