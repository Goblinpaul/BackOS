"""Fase 4, peça 5b: `com.apple.quarantine` on a file received from the other machine, so Gatekeeper
treats it as downloaded. Value `0081;<hex time>;WindowsOS;`. Raises OSError when it cannot be set
(the caller then keeps the file out of the clipboard)."""

import ctypes
import ctypes.util
import os
import time

ATTRIBUTE = "com.apple.quarantine"
AGENT = "WindowsOS"
FLAGS = "0081"


def value(now=None) -> bytes:
    stamp = int(time.time() if now is None else now)
    return ("%s;%x;%s;" % (FLAGS, stamp, AGENT)).encode("ascii")


def _libc():
    libc = ctypes.CDLL(ctypes.util.find_library("c") or "libc.dylib", use_errno=True)
    libc.setxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]
    libc.setxattr.restype = ctypes.c_int
    libc.getxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]
    libc.getxattr.restype = ctypes.c_ssize_t
    return libc


def mark_downloaded(path, now=None) -> None:
    data = value(now)
    libc = _libc()
    if libc.setxattr(os.fsencode(path), ATTRIBUTE.encode("ascii"), data, len(data), 0, 0) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), os.fspath(path))


def read_quarantine(path):
    """The attribute's text, or None."""
    libc = _libc()
    buf = ctypes.create_string_buffer(256)
    n = libc.getxattr(os.fsencode(path), ATTRIBUTE.encode("ascii"), buf, len(buf), 0, 0)
    return None if n < 0 else buf.raw[:n].decode("ascii", "replace")
