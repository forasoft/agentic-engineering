from pathlib import Path
from hlskit.playlist import parse_media_playlist

FIX = Path(__file__).parent / "fixtures"


def test_parse_vod():
    pl = parse_media_playlist((FIX / "vod.m3u8").read_text())
    assert pl.target_duration == 6
    assert len(pl.segments) == 4
    assert pl.endlist
