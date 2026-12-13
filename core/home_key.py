"""WindowsOS: the guaranteed way home. Esc pressed three times in quick succession, while this
machine's input is on another machine, brings it back. The decision is made on this machine's own
key hook, before anything goes on the network, so a stuck or silent peer cannot hold the input.

Holding Esc does not count (auto-repeat sends downs without ups), and any other key pressed in
between starts the count over, so Esc in an app or a game does not trip it by accident."""

TAPS = 3
WINDOW_SECONDS = 1.0


class TripleTap:
    def __init__(self, taps: int = TAPS, window: float = WINDOW_SECONDS) -> None:
        self.taps = taps
        self.window = window
        self._times = []
        self._held = False
        self._swallow_up = False

    def feed(self, down: bool, now: float) -> bool:
        """One Esc event. True on the press that completes the taps; the count then starts over."""
        if not down:
            self._held = False
            return False
        if self._held:
            return False
        self._held = True
        self._times = [t for t in self._times if now - t <= self.window] + [now]
        if len(self._times) >= self.taps:
            self._times = []
            return True
        return False

    def other(self) -> None:
        """Any other key went down: the taps were not one gesture."""
        self._times = []

    def handle(self, is_esc: bool, down: bool, now: float, away: bool, go_home) -> bool:
        """One key event from a platform hook. Calls `go_home()` and returns True (swallow the
        event) on the completing press while `away`, and also swallows that press's release so the
        peer never sees half a key. Every other event returns False and passes on as before."""
        if not is_esc:
            if down:
                self.other()
            return False
        if not down and self._swallow_up:
            self._swallow_up = False
            self._held = False
            return True
        if self.feed(down, now) and away:
            self._swallow_up = True
            go_home()
            return True
        return False
