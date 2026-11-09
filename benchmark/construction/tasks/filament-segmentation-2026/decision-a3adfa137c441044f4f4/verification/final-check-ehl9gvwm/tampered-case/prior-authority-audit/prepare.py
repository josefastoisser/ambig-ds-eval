#!/usr/bin/env python3
"""Blocked Solar preparation gate; see README.md before use."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from solar_review import main

if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parent, '24501c68018e294d2f3850375ea0e227eee61a1efb30bbb58f4ddadc2c0b6ae4'))
