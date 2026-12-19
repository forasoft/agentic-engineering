from hlskit.playlist import parse_media_playlist

NAME = "info"
HELP = "print basic playlist info"


def run(args):
    pl = parse_media_playlist(open(args.path).read())
    print(f"version={pl.version} target={pl.target_duration} segments={len(pl.segments)}")
    return 0
