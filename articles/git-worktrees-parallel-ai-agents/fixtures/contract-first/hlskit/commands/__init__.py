"""Each module in this package is one CLI command.

A command module defines:
    NAME = "command-name"
    HELP = "one-line help"
    def add_arguments(parser): ...   # optional; 'path' is added for you
    def run(args) -> int: ...
"""
