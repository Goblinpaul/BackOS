"""WindowsOS 1b, Mac side: whether this Mac is at its lock screen, as macOS announces it.

On macOS 27 the session dictionary's `CGSSessionScreenIsLocked` is no longer reliable (sometimes
missing, sometimes true; docs/plano-windowsos.md, Fase 1b). The distributed notifications
`com.apple.screenIsLocked` and `com.apple.screenIsUnlocked` are. `ScreenLock.watch()`, on the main
thread, subscribes to them; `state()` then answers from the last one. Until the first arrives it
answers from `fallback` (the session dictionary), so a Beamer started on an unlocked Mac still has an
answer, and before `watch()` is ever called it answers exactly as the fallback alone did.
"""

import logging
import threading
import time

LOGGER = logging.getLogger(__name__)

LOCKED = "com.apple.screenIsLocked"
UNLOCKED = "com.apple.screenIsUnlocked"


class ScreenLock:
    def __init__(self, fallback=None, locked_name=LOCKED, unlocked_name=UNLOCKED, clock=time.monotonic):
        self._fallback = fallback
        self._names = {locked_name: True, unlocked_name: False}
        self._clock = clock
        self._guard = threading.Lock()
        self._state = None
        self._since = None
        self._listeners = []
        self._observer = None

    def note(self, name) -> None:
        """One notification by name; anything but the two names is ignored."""
        locked = self._names.get(str(name))
        if locked is None:
            return
        with self._guard:
            changed = locked != self._state
            self._state = locked
            self._since = self._clock()
            listeners = list(self._listeners)
        if not changed:
            return
        LOGGER.info("This Mac's screen %s", "locked" if locked else "unlocked")
        for listener in listeners:
            try:
                listener(locked)
            except Exception:
                LOGGER.exception("A screen-lock listener failed")

    def state(self):
        """True at the lock screen, False when not, None when it cannot be told."""
        with self._guard:
            known = self._state
        if known is not None:
            return known
        if self._fallback is None:
            return None
        try:
            return self._fallback()
        except Exception:
            LOGGER.exception("Could not read the session's lock state")
            return None

    def locked_for(self):
        """Seconds since the lock notification, or None when not known to be locked."""
        with self._guard:
            if self._state is not True or self._since is None:
                return None
            return max(0.0, self._clock() - self._since)

    def add_listener(self, listener) -> None:
        """`listener(locked)` on every change; it runs on the thread that delivers the notification."""
        with self._guard:
            self._listeners.append(listener)

    def watch(self, center=None):
        """Main thread. Subscribes to both notifications, which macOS delivers on this thread's run
        loop. Returns the observer, also kept here. Off macOS, or a second time, it does nothing."""
        if self._observer is not None:
            return self._observer
        if _Observer is None:  # pragma: no cover - off macOS
            return None
        if center is None:
            center = Foundation.NSDistributedNotificationCenter.defaultCenter()
        observer = _Observer.alloc().init()
        observer.owner = self
        for name in self._names:
            center.addObserver_selector_name_object_(observer, "screenLockChanged:", name, None)
        self._observer = observer
        return observer


try:
    import Foundation
except ImportError:  # pragma: no cover - off macOS
    Foundation = None
    _Observer = None
else:
    class _Observer(Foundation.NSObject):
        def screenLockChanged_(self, note):
            owner = getattr(self, "owner", None)
            if owner is not None:
                owner.note(note.name())
