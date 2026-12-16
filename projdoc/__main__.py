"""Izinkan `python -m projdoc ...`."""
import sys

from .cli.main import run

if __name__ == "__main__":
    sys.exit(run())
