Write a Python function `validate_media_playlist(text: str) -> list` that checks an HLS media playlist and returns a list of error codes (order does not matter, no duplicates; empty list when valid).

Error codes:
- "MISSING_EXTM3U": the first non-empty line is not #EXTM3U.
- "MISSING_TARGETDURATION": there is no #EXT-X-TARGETDURATION tag.
- "SEGMENT_EXCEEDS_TARGET": some #EXTINF duration, rounded to the nearest integer, is greater than the target duration (RFC 8216 rule). Only check this when TARGETDURATION exists.
- "MEDIA_SEQUENCE_NOT_INT": #EXT-X-MEDIA-SEQUENCE is present but its value is not a non-negative integer.
- "NO_SEGMENTS": there is no #EXTINF tag.
- "MISSING_ENDLIST": #EXT-X-PLAYLIST-TYPE is VOD but there is no #EXT-X-ENDLIST.

Round .5 up (e.g. 6.5 -> 7). Standard library only.

Put your final function in solution.py in this directory (entrypoint: validate_media_playlist).
