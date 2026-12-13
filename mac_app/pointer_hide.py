"""Hide the Mac's pointer while it drives the other machine.

With the mouse dissociated (bridge._set_cursor_follows_mouse) the pointer sits pinned where it
crossed, a sliver at a corner. Hiding it needs two things: CGDisplayHideCursor, which only works
for a process that is frontmost unless the connection is told otherwise, hence the private
CGSSetConnectionProperty call. Hide and show are counted by the window server, so this keeps one
flag and calls each once per redirect: a second hide would need a second show.

The hide belongs to this process's connection to the window server, so if Beamer dies while the
pointer is hidden the server gives it back with the connection. A normal exit shows it on the way
out (atexit, and the controller's stop).

The other way the pointer goes missing is not a hide but an obscure: the front app's "hide until
the mouse moves" (an NSTextView does it on every key press, so the keys a peer types obscure it).
The real mouse brings it back; a move this app posts does not, and neither does CGSRevealCursor on
this app's own connection, which only undoes an obscure that connection made. Measured on the Mac
(23-11-2026): an obscure made by another process (alive or already gone) stays after a reveal or a
CGDisplayShowCursor from here, and goes when this connection, with SetsCursorInBackground set,
obscures and then reveals. Without that property neither call does anything. Obscure-then-reveal
never touches a hide count, so a pointer someone hid on purpose stays hidden.
"""

import atexit
import ctypes
import logging
import threading
import time

try:
    import Quartz
except ImportError:  # pragma: no cover - exercised only off macOS
    Quartz = None

_CORE_GRAPHICS = "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
_CORE_FOUNDATION = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
_UTF8 = 0x08000100

# How often a driven pointer is checked for being hidden, and how often that is logged.
REVEAL_CHECK_SECONDS = 0.2
REVEAL_LOG_SECONDS = 2.0
_reveal_lock = threading.Lock()
_reveal_state = {"checked": 0.0, "logged": 0.0, "count": 0, "calls": None}


def _visible(quartz):
    """What the window server says, or None where it cannot be asked (a fake Quartz)."""
    probe = getattr(quartz, "CGCursorIsVisible", None)
    if probe is None:
        return None
    try:
        return bool(probe())
    except Exception:
        return None


def _private_cursor_calls():
    cg = ctypes.CDLL(_CORE_GRAPHICS)
    cg.CGSMainConnectionID.restype = ctypes.c_int
    for name in ("CGSObscureCursor", "CGSRevealCursor"):
        getattr(cg, name).argtypes = [ctypes.c_int]
        getattr(cg, name).restype = ctypes.c_int
    return cg.CGSMainConnectionID, cg.CGSObscureCursor, cg.CGSRevealCursor


def unobscure(calls, background) -> str:
    """Clear an obscure, whoever made it: SetsCursorInBackground on this connection, then this
    connection's own obscure and reveal (see the module doc). Never shows a hidden pointer, and
    never raises: what happened comes back as text for the log."""
    steps = []
    try:
        background()
    except Exception as error:
        steps.append("background failed: %r" % (error,))
    try:
        connection, obscure, reveal = calls()
        cid = connection()
        steps.append("obscure %s reveal %s" % (obscure(cid), reveal(cid)))
    except Exception as error:
        steps.append("reveal failed: %r" % (error,))
    return "; ".join(steps)


def _cached_calls():
    if _reveal_state["calls"] is None:
        _reveal_state["calls"] = _private_cursor_calls()
    return _reveal_state["calls"]


def reveal_if_hidden(quartz=Quartz, logger=None, now=time.monotonic, calls=None, background=None) -> None:
    """A peer is moving this Mac's pointer: make sure it can be seen.

    A pointer obscured until the mouse moves (typing does that) is not brought back by a posted
    move the way the Mac's own mouse brings it back, so the person driving from the other machine
    sees nothing move. Checked a few times a second; an obscure is cleared with unobscure. No
    CGDisplayShowCursor here: the hide counts are PointerHider's, one show per hide, and a show
    from here would undo a hide made on purpose (or none at all). What was found goes to the log;
    the visibility read right after is not proof either way, the window server applies it later."""
    logger = logger or logging.getLogger("Beamer")
    if background is None:
        background = allow_background_hiding if quartz is Quartz else (lambda: None)
    with _reveal_lock:
        moment = now()
        if moment - _reveal_state["checked"] < REVEAL_CHECK_SECONDS:
            return
        _reveal_state["checked"] = moment
        if _visible(quartz) is not False:
            return
        done = unobscure(calls or _cached_calls, background)
        _reveal_state["count"] += 1
        if moment - _reveal_state["logged"] >= REVEAL_LOG_SECONDS:
            _reveal_state["logged"] = moment
            logger.info(
                "the pointer was hidden while a peer moved it (%d so far): %s",
                _reveal_state["count"], done,
            )


def allow_background_hiding() -> None:
    """Tell the window server this connection may set the cursor while another app is frontmost."""
    cf = ctypes.CDLL(_CORE_FOUNDATION)
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
    key = cf.CFStringCreateWithCString(None, b"SetsCursorInBackground", _UTF8)
    true = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue").value
    cg = ctypes.CDLL(_CORE_GRAPHICS)
    cg._CGSDefaultConnection.restype = ctypes.c_int
    cg.CGSSetConnectionProperty.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    cg.CGSSetConnectionProperty.restype = ctypes.c_int
    connection = cg._CGSDefaultConnection()
    status = cg.CGSSetConnectionProperty(connection, connection, key, true)
    if status != 0:
        raise OSError(f"CGSSetConnectionProperty returned {status}")


class PointerHider:
    """One hide, one show: a flag keeps the window server's count for this hider at 0 or 1, so a
    second hide never needs a second show and a show without a hide does nothing. Each hider has
    its own flag (the redirect and the idle hide are counted apart, as the server counts them)."""

    def __init__(self, quartz=Quartz, background=None, logger=None, name="pointer"):
        self.quartz = quartz
        self.name = name
        # The private call is for the real window server only; a fake Quartz gets a no-op.
        self.background = background or (allow_background_hiding if quartz is Quartz else (lambda: None))
        self.logger = logger or logging.getLogger("Beamer")
        self._lock = threading.Lock()
        self._hidden = False
        self._background_failed_logged = False
        atexit.register(self.show)

    @property
    def hidden(self) -> bool:
        return self._hidden

    def _allow_background(self) -> None:
        """Before every hide and every show, as Deskflow does: from the background a show only
        takes while the connection has the property, and the window server does not promise to
        keep it. A failure is logged once and the call goes ahead."""
        try:
            self.background()
        except Exception:
            if not self._background_failed_logged:
                self._background_failed_logged = True
                self.logger.exception("could not let the pointer hide while another app is frontmost")

    def hide(self) -> None:
        with self._lock:
            if self._hidden:
                return
            self._allow_background()
            try:
                status = self.quartz.CGDisplayHideCursor(self.quartz.CGMainDisplayID())
            except Exception:
                self.logger.exception("could not hide the pointer")
                return
            if status == 0:
                self._hidden = True
                self.logger.info("pointer hide (%s)", self.name)
            else:
                self.logger.warning("the system would not hide the pointer (%s)", status)

    def show(self) -> None:
        with self._lock:
            if not self._hidden:
                return
            self._hidden = False
            self._allow_background()
            try:
                status = self.quartz.CGDisplayShowCursor(self.quartz.CGMainDisplayID())
            except Exception:
                self.logger.exception("could not show the pointer")
                return
            # No CGCursorIsVisible here: read straight after the call it still gives the old state.
            self.logger.info("pointer show (%s): status %s", self.name, status)
