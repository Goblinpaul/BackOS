"""WindowsOS: locking one machine locks every connected machine.

Each app polls its own lock state. When this machine goes from unlocked to locked on its own (Win+L,
Ctrl+Cmd+Q, the lid), `broadcast()` tells every capable peer, which locks itself through
`lock_requested`. A machine locked at a peer's request does not broadcast its own lock back, so the
message never bounces. Unlocking is never shared: each machine unlocks with its own password."""

import logging
import threading
import time

LOGGER = logging.getLogger(__name__)

CAPABILITY = "lock"
POLL_SECONDS = 1.0
# A lock this soon after a peer asked for one is that request taking effect, not a new lock.
ECHO_SECONDS = 10.0


class LockAll:
    def __init__(self, is_locked, lock_screen, broadcast, clock=time.monotonic, poll_seconds=POLL_SECONDS,
                 enabled=lambda: True):
        # `enabled` is this machine's own `lock_all` setting: off, it neither sends nor obeys a lock.
        self._enabled = enabled
        self._is_locked = is_locked
        self._lock_screen = lock_screen
        self._broadcast = broadcast
        self._clock = clock
        self._poll_seconds = poll_seconds
        self._locked = None
        self._requested_at = float("-inf")
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="WindowsOS-lock-all", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(self._poll_seconds):
            try:
                self.poll_once()
            except Exception:
                LOGGER.exception("Lock-all poll failed")

    def poll_once(self) -> None:
        locked = self._is_locked()
        if locked is None:
            return
        was, self._locked = self._locked, bool(locked)
        if self._locked and was is False and self._clock() - self._requested_at > ECHO_SECONDS and self._enabled():
            LOGGER.info("This machine locked; locking the others")
            self._broadcast()

    def lock_requested(self, peer=None) -> None:
        """A peer locked: lock this machine too, unless it already is."""
        if self._locked or not self._enabled():
            return
        self._requested_at = self._clock()
        LOGGER.info("A peer locked; locking this machine")
        try:
            self._lock_screen()
        except Exception:
            LOGGER.exception("Could not lock this machine")
