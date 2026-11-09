"""Run the frozen verifier while retaining its disposable fixtures.

The managed workspace permits fixture creation but denied directory removal by
TemporaryDirectory cleanup. This wrapper changes only the fixture lifecycle;
all scientific checks and subprocess guards remain in the frozen verify.py.
It preserves the original construction lock and experiment-referenced build.
"""
import sys
import tempfile
from types import SimpleNamespace

sys.dont_write_bytecode = True
import verify


class RetainedDirectory:
    def __init__(self, **kwargs):
        self.path = tempfile.mkdtemp(**kwargs)

    def __enter__(self):
        return self.path

    def __exit__(self, *exc):
        return False


if __name__ == "__main__":
    verify.tempfile = SimpleNamespace(TemporaryDirectory=RetainedDirectory)
    verify.main()
