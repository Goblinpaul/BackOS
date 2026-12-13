"""The sign-in watcher (`--vigia`): no window, no tray, no Qt.

Started by the sign-in task in "only when the Mac turns on" mode. It waits, cheaply, until a paired
Mac is on the network, then starts the app (`--hidden`) and ends. It never starts a second app (the
app's own instance mutex is checked each round) nor a second watcher (its own mutex).

Detection, main: the pairing beacon. Both ends run core.pairing.PairingService, whose version 3
beacon (UDP, the pairing port, every two seconds) always carries the machine id. Each round the
watcher sends a `find` in broadcast, to draw a beacon at once, and listens on the pairing port for
the length of the round (a blocking read with a timeout, no busy loop). A beacon matches a paired
Mac in settings.json by machine id; one that carries no id (an older Mac) matches by its exact name
and platform macos. A beacon with another id never matches, whatever name it bears. The saved
address plays no part, so a Mac that got a new address from the router is found all the same.

Who saves the new address: not the watcher, which never writes settings.json. It starts the app,
and the app's own link follows the beacon (core.link, `follow`) and saves the address only after
the link authenticates.

Detection, fallback: a bare TCP connect to the saved host and link port, closed at once with
nothing sent. It is the only detection when the pairing port cannot be bound, and a slower second
check otherwise (every few rounds). Every probe is a connection the Mac accepts and drops, so its
log gets one "handshake ended" line per probe.

Everything that touches the system (mutexes, sockets, clock, spawn) is a parameter, so tests run
with fakes. Nothing here logs a host, port, token, name or id.
"""

from __future__ import annotations

import ctypes
import json
import logging
import os
import socket
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable, Iterable, Optional

import app_dir
from core import portable_runtime

LOGGER = logging.getLogger("vigia")

VIGIA_NAME = "WindowsOS.Vigia"
FIRST_INTERVAL = 15.0
MAX_INTERVAL = 30.0
BACKOFF = 1.5
PROBE_TIMEOUT = 1.5
PROBE_EVERY = 4
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000
SYNCHRONIZE = 0x00100000
ERROR_FILE_NOT_FOUND = 2
ERROR_ACCESS_DENIED = 5
ERROR_ALREADY_EXISTS = 183


def app_mutex_name() -> str:
    """The app's single-instance mutex (kvm_bridge_win._claim_instance)."""
    return "Local\\" + app_dir.INSTANCE_NAME + portable_runtime.instance_suffix()


def vigia_mutex_name() -> str:
    return "Local\\" + VIGIA_NAME + portable_runtime.instance_suffix()


def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    kernel32.OpenMutexW.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    return kernel32


def app_is_running() -> bool:
    """True when the app holds its mutex. Access denied also means it exists (an elevated app)."""
    kernel32 = _kernel32()
    handle = kernel32.OpenMutexW(SYNCHRONIZE, False, app_mutex_name())
    if handle:
        kernel32.CloseHandle(handle)
        return True
    return ctypes.get_last_error() == ERROR_ACCESS_DENIED


def claim_vigia() -> Optional[Callable[[], None]]:
    """The function that gives the watcher's lock back, or None when another watcher holds it."""
    kernel32 = _kernel32()
    handle = kernel32.CreateMutexW(None, False, vigia_mutex_name())
    error = ctypes.get_last_error()
    if not handle:
        return None
    if error == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return lambda: kernel32.CloseHandle(handle)


def settings_path() -> Path:
    if portable_runtime.enabled():
        return portable_runtime.settings_path()
    return app_dir.app_dir() / app_dir.SETTINGS_NAME


def mac_endpoints(path: Optional[Path] = None) -> list:
    """(host, port) of every paired Mac that has an address, read from settings.json without
    touching it. An unreadable or foreign file is no Macs, never an error."""
    try:
        data = json.loads((path or settings_path()).read_text(encoding="utf-8"))
        peers = data["peers"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    found = []
    for entry in peers if isinstance(peers, list) else []:
        if not isinstance(entry, dict) or entry.get("platform") != "macos":
            continue
        host, port = entry.get("host"), entry.get("port")
        if isinstance(host, str) and host and isinstance(port, int) and not isinstance(port, bool) and 0 < port < 65536:
            found.append((host, port))
    return found


def mac_peers(path: Optional[Path] = None) -> list:
    """The paired Macs to look for by beacon: dicts with `id` and `name` (None when the entry has
    none), from settings.json, read without touching it. An unreadable file is no Macs."""
    try:
        data = json.loads((path or settings_path()).read_text(encoding="utf-8"))
        peers = data["peers"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    found = []
    for entry in peers if isinstance(peers, list) else []:
        if not isinstance(entry, dict) or entry.get("platform") != "macos":
            continue
        ident, name = entry.get("id"), entry.get("name")
        found.append({"id": ident if isinstance(ident, str) and ident else None,
                      "name": name if isinstance(name, str) and name else None})
    return found


def beacon_matches(message, peers: Iterable) -> bool:
    """Whether a decoded datagram is the beacon of one of the paired Macs `peers` (mac_peers).
    A beacon with an id matches a saved Mac with that same id; a saved Mac without one (paired by an
    older version) matches by exact name and platform macos, and so does any saved Mac when the
    beacon has no id (an older Mac)."""
    if not isinstance(message, dict) or message.get("type") != "beacon":
        return False
    beacon_id = message.get("id")
    name = message.get("name")
    by_name = message.get("platform") == "macos" and isinstance(name, str) and bool(name)
    for peer in peers:
        if peer.get("id") is not None and beacon_id is not None:
            if isinstance(beacon_id, str) and peer.get("id") == beacon_id:
                return True
        elif by_name and peer.get("name") == name:
            return True
    return False


class BeaconListener:
    """Listens for the paired Macs' pairing beacon. `round(peers, seconds)` sends a `find` to the
    broadcast addresses, then blocks on the socket for at most `seconds`: True when a paired Mac's
    beacon came, False when the time ran out, None when the socket cannot be had or broke (the
    caller then falls back to the TCP probe for that round). A socket that failed to open is tried
    again on a later round."""

    MAX_DATAGRAMS = 500

    def __init__(self, *, open_socket=None, targets=None, decode=None, find=None,
                 clock=time.monotonic, sleep=time.sleep):
        """Each of `open_socket()`, `targets()` (broadcast addresses), `decode(bytes)` and `find`
        (the datagram that draws a beacon) defaults to core.pairing's, imported on first use."""
        self._open_socket = open_socket
        self._targets = targets
        self._decode = decode
        self._find = find
        self._clock = clock
        self._sleep = sleep
        self._sock = None

    def _bind(self):
        if None in (self._open_socket, self._targets, self._decode, self._find):
            from core import pairing
            self._open_socket = self._open_socket or (lambda: pairing._udp_socket(pairing.PAIRING_PORT))
            self._targets = self._targets or (lambda: pairing.broadcast_targets(pairing.PAIRING_PORT))
            self._decode = self._decode or pairing.decode
            self._find = self._find or pairing.encode({"type": pairing.MSG_FIND})
        return self._open_socket()

    def close(self) -> None:
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    SLICE = 2.0

    def round(self, peers: list, seconds: float, stop: Optional[Callable[[], bool]] = None) -> Optional[bool]:
        """`stop()`, checked after each SLICE seconds of quiet, ends the round early (False): the
        app opened meanwhile and wants the pairing port."""
        if self._sock is None:
            try:
                self._sock = self._bind()
            except OSError:
                LOGGER.info("pairing port not available; using the TCP probe")
                return None
        sock = self._sock
        try:
            for target in self._targets():
                try:
                    sock.sendto(self._find, target)
                except OSError:
                    continue
            deadline = self._clock() + seconds
            for _ in range(self.MAX_DATAGRAMS):
                left = deadline - self._clock()
                if left <= 0:
                    return False
                sock.settimeout(min(left, self.SLICE) if stop is not None else left)
                try:
                    data, _address = sock.recvfrom(4096)
                except socket.timeout:
                    if stop is not None and self._clock() < deadline and not stop():
                        continue
                    return False
                except ConnectionResetError:
                    continue
                if peers and beacon_matches(self._decode(data), peers):
                    return True
            # A flood of other datagrams: wait out the rest of the round rather than spin.
            self._sleep(max(0.0, deadline - self._clock()))
            return False
        except OSError:
            self.close()
            return None


def probe(host: str, port: int, timeout: float = PROBE_TIMEOUT) -> bool:
    """A TCP connect that sends nothing."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def spawn_app() -> None:
    """The app in the tray, detached from this watcher and with no console."""
    if getattr(sys, "frozen", False):
        command = [sys.executable, "--hidden"]
    else:
        command = [sys.executable, str(Path(__file__).with_name("kvm_bridge_win.py")), "--hidden"]
    subprocess.Popen(
        command, cwd=os.path.dirname(command[0] if getattr(sys, "frozen", False) else command[1]),
        creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW,
        env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
        close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def still_vigia_mode() -> bool:
    """True while the sign-in task is on and still names this watcher (Mac mode)."""
    import autostart_win
    return autostart_win.task_mode() == autostart_win.MODE_MAC


def watch(
    *,
    mode_is_mac: Callable[[], bool] = still_vigia_mode,
    app_running: Callable[[], bool] = app_is_running,
    endpoints: Callable[[], Iterable] = mac_endpoints,
    reachable: Callable[[str, int], bool] = probe,
    spawn: Callable[[], None] = spawn_app,
    sleep: Callable[[float], None] = time.sleep,
    first_interval: float = FIRST_INTERVAL,
    max_interval: float = MAX_INTERVAL,
    max_rounds: Optional[int] = None,
    beacon: Optional[BeaconListener] = None,
    peers: Callable[[], list] = mac_peers,
    probe_every: int = PROBE_EVERY,
) -> str:
    """The loop. Returns why it ended: "app-running", "started", "mode-changed" or "rounds"
    (tests only). A round that fails is logged and the loop goes on at the normal interval.

    With a `beacon` listener and at least one paired Mac, a round is the listening itself (it lasts
    the interval, so the wait is a blocking read, not a sleep) and the TCP probe is a second check
    every `probe_every` rounds. Without a listener, or when its socket cannot be had, the round is
    the TCP probe and `sleep`, as before."""
    interval = first_interval
    rounds = 0
    while max_rounds is None or rounds < max_rounds:
        rounds += 1
        waited = False
        try:
            if app_running():
                LOGGER.info("app already running; watcher ends")
                return "app-running"
            try:
                changed = not mode_is_mac()
            except OSError:
                changed = False
            if changed:
                LOGGER.info("start mode is no longer the Mac one; watcher ends")
                return "mode-changed"
            wanted = list(peers()) if beacon is not None else []
            probe_due = not wanted or (rounds - 1) % max(1, probe_every) == 0
            if probe_due and any(reachable(host, port) for host, port in endpoints()):
                LOGGER.info("a paired Mac answered; starting the app")
                spawn()
                return "started"
            if wanted:
                heard = beacon.round(wanted, interval, stop=app_running)
                if heard:
                    LOGGER.info("a paired Mac's beacon was heard; starting the app")
                    spawn()
                    return "started"
                waited = heard is False
                if heard is None and not probe_due and any(reachable(host, port) for host, port in endpoints()):
                    LOGGER.info("a paired Mac answered; starting the app")
                    spawn()
                    return "started"
        except Exception:
            LOGGER.exception("round failed; trying again next round")
        if not waited:
            sleep(interval)
        interval = min(max_interval, interval * BACKOFF)
    return "rounds"


def _log_to_file() -> None:
    directory = settings_path().parent
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(directory / "Vigia.log", maxBytes=100_000, backupCount=1, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)


def run(*, claim=claim_vigia, **watch_arguments) -> int:
    """Entry point for `--vigia`. 0 whenever it ended on purpose."""
    release = claim()
    if release is None:
        return 0
    listener = watch_arguments.pop("beacon", None) or BeaconListener()
    try:
        _log_to_file()
        LOGGER.info("watcher started")
        watch(beacon=listener, **watch_arguments)
        return 0
    except Exception:
        LOGGER.exception("watcher failed")
        return 1
    finally:
        listener.close()
        release()
