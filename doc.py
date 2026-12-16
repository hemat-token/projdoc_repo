#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pembungkus tipis agar `python doc.py <path>` tetap berjalan seperti skrip tunggal sebelumnya."""
import sys

from projdoc.cli.main import run

if __name__ == "__main__":
    sys.exit(run())
