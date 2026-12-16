"""Command-line entry point. Subcommands are added by their tickets."""

import argparse
import sys

from gnda import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gnda", description="GFAC Global News Data Agent")
    parser.add_argument("--version", action="version", version=f"gnda {__version__}")
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
