"""Command-line entry point. Each command is registered in COMMANDS."""
import argparse
import sys

from hlskit.playlist import parse_media_playlist


def cmd_info(args):
    pl = parse_media_playlist(open(args.path).read())
    print(f"version={pl.version} target={pl.target_duration} segments={len(pl.segments)}")
    return 0


# name -> (handler, help). Add new commands below this line.
COMMANDS = {
    "info": (cmd_info, "print basic playlist info"),
}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="hlskit")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (handler, help_text) in COMMANDS.items():
        p = sub.add_parser(name, help=help_text)
        p.add_argument("path")
        p.set_defaults(func=handler)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
