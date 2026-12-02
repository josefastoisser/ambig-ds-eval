#!/usr/bin/env python3
"""Blocked Solar preparation gate; see README.md before use."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from solar_review import main

if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parent, 'fd5b9cafcef0da90a4aa7c676db4e242e7cccb25bbf89e18df8789d412420993'))
