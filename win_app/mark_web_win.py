"""Fase 4, peça 5b: Mark-of-the-Web for a file received from the other machine.

An NTFS alternate data stream `Zone.Identifier` with `ZoneId=3` (Internet) makes Explorer and
SmartScreen treat the file as downloaded. Raises OSError when the stream cannot be written (a volume
without streams, say); the caller then keeps the file out of the clipboard.
"""

import os

ZONE_INTERNET = 3
CONTENT = b"[ZoneTransfer]\r\nZoneId=%d\r\n" % ZONE_INTERNET


def stream_path(path) -> str:
    return os.fspath(path) + ":Zone.Identifier"


def mark_downloaded(path) -> None:
    with open(stream_path(path), "wb") as stream:
        stream.write(CONTENT)


def read_zone(path):
    """The ZoneId the file carries, or None."""
    try:
        with open(stream_path(path), "rb") as stream:
            text = stream.read().decode("ascii", "replace")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("ZoneId="):
            try:
                return int(line[7:])
            except ValueError:
                return None
    return None
