"""Core data model: parse an HLS media playlist (RFC 8216)."""
from dataclasses import dataclass, field


@dataclass
class Segment:
    duration: float
    uri: str


@dataclass
class MediaPlaylist:
    version: int = 3
    target_duration: int = 0
    media_sequence: int = 0
    endlist: bool = False
    segments: list = field(default_factory=list)


def parse_media_playlist(text: str) -> MediaPlaylist:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines or lines[0] != "#EXTM3U":
        raise ValueError("not an HLS playlist: missing #EXTM3U")
    pl = MediaPlaylist()
    pending = None
    for ln in lines[1:]:
        if ln.startswith("#EXT-X-VERSION:"):
            pl.version = int(ln.split(":", 1)[1])
        elif ln.startswith("#EXT-X-TARGETDURATION:"):
            pl.target_duration = int(ln.split(":", 1)[1])
        elif ln.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            pl.media_sequence = int(ln.split(":", 1)[1])
        elif ln == "#EXT-X-ENDLIST":
            pl.endlist = True
        elif ln.startswith("#EXTINF:"):
            pending = float(ln.split(":", 1)[1].split(",", 1)[0])
        elif not ln.startswith("#"):
            if pending is None:
                raise ValueError(f"segment without #EXTINF: {ln}")
            pl.segments.append(Segment(pending, ln))
            pending = None
    return pl
