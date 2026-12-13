"""How long a link that is down waits before it dials again (redesign 07, auto-conexao).

The first wait is the link's own reconnect interval (two seconds by default), and every failed try
after it doubles the wait up to a ceiling: thirty seconds for the default interval, fifteen times
the interval for any other (a test that dials every 0.05 s stays fast). Each wait is shortened by a
random amount of up to 20 %, so two machines that lost the link at the same instant do not dial
each other in lockstep, and a wait never goes over the ceiling. A link that comes up starts again
from the first wait; so does one woken on purpose (`reset`), as after a network change or a wake
from sleep."""

import random
import threading

FIRST_SECONDS = 2.0
CEILING_SECONDS = 30.0
JITTER = 0.2


class Backoff:
    def __init__(self, first=FIRST_SECONDS, ceiling=None, jitter=JITTER, rng=None):
        first = float(first)
        if first <= 0:
            raise ValueError("the first wait must be greater than zero")
        if ceiling is None:
            ceiling = CEILING_SECONDS if first == FIRST_SECONDS else first * (CEILING_SECONDS / FIRST_SECONDS)
        self.first = first
        self.ceiling = max(first, float(ceiling))
        self.jitter = min(max(float(jitter), 0.0), 1.0)
        self._random = (rng or random.Random()).random
        self._lock = threading.Lock()
        self._next = first

    @property
    def upcoming(self):
        """The wait the next failure would get before its jitter."""
        with self._lock:
            return self._next

    def failed(self):
        """A try failed: the wait before the next one, then the wait after that doubles."""
        with self._lock:
            base = self._next
            self._next = min(self.ceiling, base * 2)
        return base * (1.0 - self.jitter * self._random())

    def reset(self):
        """The link came up, or something worth dialling at once happened: start again."""
        with self._lock:
            self._next = self.first
