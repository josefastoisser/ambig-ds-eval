#!/usr/bin/env python3
"""Blocked Solar preparation gate; see README.md before use."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from solar_review import main

if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parent, '9c1204c126c4d8cea44090a2b2f34aa7f679455aa31ffe8d24a7b73c74a79ebc'))
