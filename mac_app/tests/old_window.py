"""Pin the old Mac window for the tests written against it.

Since cbcaeb4 the native window is the default (nativo_mac.enabled()); these tests measure the old
one, which BEAMER_NATIVO=antigo still brings back. A module that imports `pin as setUpModule,
unpin as tearDownModule` runs on the old window and leaves the variable as it found it.
"""
import os

_saved = []


def pin():
    _saved.append(os.environ.get("BEAMER_NATIVO"))
    os.environ["BEAMER_NATIVO"] = "antigo"


def unpin():
    before = _saved.pop() if _saved else None
    if before is None:
        os.environ.pop("BEAMER_NATIVO", None)
    else:
        os.environ["BEAMER_NATIVO"] = before
