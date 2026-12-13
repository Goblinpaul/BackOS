"""WindowsOS, Mac side: lock state, locking the screen, and keeping the Mac awake while a peer drives it."""

import ctypes
import logging
import os
import sys

LOGGER = logging.getLogger(__name__)

_LOGIN = "/System/Library/PrivateFrameworks/login.framework/login"
_IOKIT = "/System/Library/Frameworks/IOKit.framework/IOKit"
_CF = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
_UTF8 = 0x08000100
_ASSERTION_ON = 255


# 1b, ON unless BEAMER_AVISO_TRANCADO=0: the lock screen as macOS announces it (screen_lock_mac).
AVISO_ENV = "BEAMER_AVISO_TRANCADO"
_screen_lock = None


def aviso_trancado() -> bool:
    return os.environ.get(AVISO_ENV) != "0"


def watch_screen_lock():
    """Main thread, once, at start-up, like keyboard_layout.watch(). Does nothing when the switch is off (BEAMER_AVISO_TRANCADO=0)."""
    global _screen_lock
    if not aviso_trancado() or _screen_lock is not None:
        return _screen_lock
    import screen_lock_mac
    lock = screen_lock_mac.ScreenLock(fallback=lambda: _session_is_locked())
    lock.watch()
    _screen_lock = lock
    return lock


def screen_locked() -> bool:
    """What the ack tells the PC driving this Mac: True only on a lock screen that is known."""
    return is_locked() is True


def is_locked():
    """True on the lock screen, False when not, None when it cannot be told. With the 1b switch on
    and watch_screen_lock() done, the answer follows macOS's own notices; otherwise the session
    dictionary alone, as before."""
    if _screen_lock is not None:
        return _screen_lock.state()
    return _session_is_locked()


def _session_is_locked():
    """The session dictionary carries CGSSessionScreenIsLocked only while the screen is locked."""
    try:
        import Quartz
        session = Quartz.CGSessionCopyCurrentDictionary()
    except Exception:
        return None
    if session is None:
        return None
    return bool(session.get("CGSSessionScreenIsLocked", False))


def lock_screen() -> None:
    ctypes.CDLL(_LOGIN).SACLockScreenImmediate()


class KeepAwake:
    """Holds a PreventUserIdleDisplaySleep assertion while `set(True)`; released on `set(False)`.
    Fails open: without IOKit it logs once and does nothing."""

    def __init__(self) -> None:
        self._api = None
        self._failed = sys.platform != "darwin"
        self._id = None

    def _load(self):
        cf = ctypes.CDLL(_CF)
        iokit = ctypes.CDLL(_IOKIT)
        make = cf.CFStringCreateWithCString
        make.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        make.restype = ctypes.c_void_p
        create = iokit.IOPMAssertionCreateWithName
        create.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        create.restype = ctypes.c_int32
        release = iokit.IOPMAssertionRelease
        release.argtypes = [ctypes.c_uint32]
        release.restype = ctypes.c_int32
        kind = make(None, b"PreventUserIdleDisplaySleep", _UTF8)
        name = make(None, b"WindowsOS: another machine is driving this Mac", _UTF8)
        if not kind or not name:
            raise OSError("CFStringCreateWithCString failed")
        return create, release, kind, name

    def set(self, on: bool) -> None:
        if self._failed:
            return
        try:
            if self._api is None:
                self._api = self._load()
            create, release, kind, name = self._api
            if on and self._id is None:
                assertion = ctypes.c_uint32(0)
                status = create(kind, _ASSERTION_ON, name, ctypes.byref(assertion))
                if status != 0:
                    raise OSError(f"IOPMAssertionCreateWithName returned {status}")
                self._id = assertion.value
            elif not on and self._id is not None:
                release(self._id)
                self._id = None
        except Exception as error:
            LOGGER.warning("Could not keep the Mac awake: %s", error)
            self._failed = True
