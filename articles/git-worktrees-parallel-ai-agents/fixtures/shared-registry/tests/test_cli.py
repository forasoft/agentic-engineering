from pathlib import Path
from hlskit.cli import main

FIX = Path(__file__).parent / "fixtures"


def test_info(capsys):
    assert main(["info", str(FIX / "vod.m3u8")]) == 0
    assert "segments=4" in capsys.readouterr().out
