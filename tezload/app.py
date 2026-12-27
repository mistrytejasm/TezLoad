"""Starts the desktop app."""

import sys


def main() -> int:
    from tezload.ui.application import run

    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
