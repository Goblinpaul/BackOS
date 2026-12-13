"""Redesign 07, item (b): the PC's boot path run from the source as a separate process, against a
fake Mac on loopback, with nothing of the installed app touched. Not a unittest (no test_ prefix).

    python boot_probe_r07.py <log-dir>

The parent makes a temporary LOCALAPPDATA (the variable app_dir.py already reads), so the child's
settings.json is <tmp>\\WindowsOS\\settings.json, never the real one, and the fake Mac listens on a
free port (never 24820). The child does what the window does when it opens: load_config over that
settings.json, a ReadFallbackPeerBook, a LinkSender started with the config. No window, no input
hooks and no responder: a second full app would fight the installed one's hooks and single instance.
The only test hook is is_local=False, because the fake Mac is on 127.0.0.1, which the real guard
(correctly) calls this PC. Each dial is timestamped by wrapping OutboundLink._connect_endpoints.

Case 1 (paired): time to the link; the fake Mac stops, the dials must come 2, 4, 8, 16, 30, 30 s
apart (up to 20 % jitter); it comes back on the same port, the link must come up and the next drop
must start again at 2 s. Case 2 (no pair): no link is made, nothing reaches a listener on the
port, and the zones stay empty. Synthetic ids and token; names Meu PC / Meu Mac."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
WIN_APP = HERE.parent.parent
ROOT = WIN_APP.parent
sys.path[:0] = [str(ROOT), str(WIN_APP)]

from core import protocol  # noqa: E402

TOKEN = protocol.id_text(bytes(range(32)))
PC_ID = protocol.id_text(bytes(range(90, 106)))
MAC_ID = protocol.id_text(bytes(range(60, 76)))


# -- child: the PC's boot path ---------------------------------------------------------------------

def child(log_path):
    import app_config
    import app_dir
    import sender
    from core import link as core_link

    out = open(log_path, "a", encoding="utf-8", buffering=1)
    t0 = time.monotonic()

    def say(event, **fields):
        out.write(json.dumps({"t": round(time.monotonic() - t0, 3), "event": event, **fields}) + "\n")

    original = core_link.OutboundLink._connect_endpoints

    def dial(self, entry, host, port, direct):
        say("dial", port=port)
        try:
            return original(self, entry, host, port, direct)
        finally:
            say("dial_end", kind=self.kind)

    core_link.OutboundLink._connect_endpoints = dial

    path = app_dir.app_dir() / app_dir.SETTINGS_NAME
    say("boot", settings_under_temp=str(path).startswith(os.environ["LOCALAPPDATA"]))
    config = app_config.load_config(path, unpaired_ok=True)
    book = app_config.ReadFallbackPeerBook(lambda: app_config.load_settings(path),
                                           lambda data: app_config.write_settings(path, data),
                                           app_config.SETTINGS_LOCK)

    def identity():
        return {"id": protocol.read_id(config.machine_id) or b"", "name": "Meu PC", "platform": "windows",
                "app": "dev", "caps": ["clipboard", "text", "settings", "displays"], "port": 0}

    links = sender.LinkSender(book, identity, zones=book.zones,
                              links=lambda owner: sender.LinkSet(owner, is_local=lambda host: False))
    links.start(config)
    say("started", links=len(links.links._links), zones=len(book.zones()))
    seen = {}
    while True:
        for token, item in list(links.links._links.items()):
            now = (item.live(), item.kind)
            if seen.get(token) != now:
                seen[token] = now
                say("state", live=now[0], kind=now[1], next_wait=item.next_wait)
        time.sleep(0.02)


# -- parent ----------------------------------------------------------------------------------------

def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def write_pc_settings(base, peers):
    import app_config
    folder = Path(base) / "WindowsOS"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "settings.json"
    data = app_config.load_settings(path)
    data["machine_id"] = PC_ID
    data["peers"] = peers
    data["zones"] = []
    app_config.write_settings(path, data)
    return path


def spawn(base, log_path):
    env = dict(os.environ, LOCALAPPDATA=str(base), PYTHONUTF8="1", QT_QPA_PLATFORM="offscreen")
    return subprocess.Popen([sys.executable, str(HERE), "--child", str(log_path)], env=env, cwd=str(WIN_APP))


def events(log_path):
    try:
        return [json.loads(line) for line in Path(log_path).read_text(encoding="utf-8").splitlines() if line.strip()]
    except FileNotFoundError:
        return []


def waits(log_path, since, until):
    """The idle time between one dial's end and the next dial's start (the backoff itself, without
    the connect that Windows takes about a second to refuse on loopback), in [since, until)."""
    items = [e for e in events(log_path) if e["event"] in ("dial", "dial_end") and e["t"] >= since
             and (until is None or e["t"] < until)]
    gaps, ended = [], None
    for item in items:
        if item["event"] == "dial_end":
            ended = item["t"]
        elif ended is not None:
            gaps.append(round(item["t"] - ended, 2))
            ended = None
    return gaps


def wait_event(log_path, match, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for item in events(log_path):
            if match(item):
                return item
        time.sleep(0.05)
    return None


def fake_mac(port=0):
    from core.tests import responder_harness as rh
    pc = rh.entry(PC_ID, "Meu PC", token=TOKEN, platform="windows", host="127.0.0.1")
    machine = rh.Machine([pc], own=protocol.read_id(MAC_ID), name="Meu Mac")
    machine.responder.start(port)
    assert rh.wait_for(lambda: machine.responder.listening_port is not None, 5)
    machine.port = machine.responder.listening_port
    return machine


def case_paired(log_dir):
    base = Path(tempfile.mkdtemp(prefix="r07-boot-paired-"))
    log_path = Path(log_dir) / "caso1-pareado.jsonl"
    log_path.unlink(missing_ok=True)
    mac = fake_mac(free_port())
    port = mac.port
    assert port != 24820
    write_pc_settings(base, [{"id": MAC_ID, "name": "Meu Mac", "platform": "macos", "token": TOKEN,
                              "host": "127.0.0.1", "port": port, "send": True, "linked": True,
                              "paired_at": 1790000000, "from_1_4": False}])
    report = {"port": port}
    started = time.monotonic()
    proc = spawn(base, log_path)
    try:
        up = wait_event(log_path, lambda e: e["event"] == "state" and e["live"], 20)
        report["seconds_to_link_from_spawn"] = round(time.monotonic() - started, 3) if up else None
        report["link_up_child_t"] = up and up["t"]
        boot = wait_event(log_path, lambda e: e["event"] == "boot", 1)
        report["settings_under_temp"] = boot and boot["settings_under_temp"]
        if not up:
            return report
        mac.stop()
        dropped = time.monotonic()
        time.sleep(96)
        dials = [e for e in events(log_path) if e["event"] == "dial"]
        down = wait_event(log_path, lambda e: e["event"] == "state" and not e["live"] and e["t"] > up["t"], 1)
        after = [e["t"] for e in dials if down and e["t"] >= down["t"]]
        report["down_at_child_t"] = down and down["t"]
        report["dials_after_drop_t"] = after
        report["gaps_after_drop_s"] = [round(b - a, 2) for a, b in zip([down["t"]] + after, after)] if down else []
        report["waits_between_dials_s"] = waits(log_path, down["t"] if down else 0, None)
        back = fake_mac(port)
        again = wait_event(log_path, lambda e: e["event"] == "state" and e["live"] and e["t"] > after[-1] if after else False, 40)
        report["relinked"] = bool(again)
        if again:
            back.stop()
            time.sleep(14)
            later = [e["t"] for e in events(log_path) if e["event"] == "dial" and e["t"] > again["t"]]
            down2 = wait_event(log_path, lambda e: e["event"] == "state" and not e["live"] and e["t"] > again["t"], 1)
            report["gaps_after_second_drop_s"] = [round(b - a, 2) for a, b in zip([down2["t"]] + later, later)] if down2 else []
            report["waits_after_second_drop_s"] = waits(log_path, again["t"], None)
        report["waits_until_relink_s"] = waits(log_path, down["t"] if down else 0, again["t"] if again else None)
        report["dropped_wall_s"] = round(time.monotonic() - dropped, 1)
    finally:
        proc.kill()
        proc.wait()
    return report


def case_unpaired(log_dir):
    base = Path(tempfile.mkdtemp(prefix="r07-boot-alone-"))
    log_path = Path(log_dir) / "caso2-sem-par.jsonl"
    log_path.unlink(missing_ok=True)
    port = free_port()
    listener = socket.socket()
    listener.bind(("127.0.0.1", port))
    listener.listen(4)
    listener.settimeout(0.2)
    reached = []

    def watch(stop):
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
                reached.append(time.monotonic())
                conn.close()
            except OSError:
                pass

    stop = threading.Event()
    threading.Thread(target=watch, args=(stop,), daemon=True).start()
    path = write_pc_settings(base, [])
    proc = spawn(base, log_path)
    try:
        started = wait_event(log_path, lambda e: e["event"] == "started", 20)
        time.sleep(10)
    finally:
        proc.kill()
        proc.wait()
        stop.set()
        listener.close()
    saved = json.loads(path.read_text(encoding="utf-8"))
    return {"port_watched": port, "links_made": started and started["links"], "zones_at_start": started and started["zones"],
            "dials": len([e for e in events(log_path) if e["event"] == "dial"]), "connections_on_port": len(reached),
            "peers_after": saved.get("peers"), "zones_after": saved.get("zones")}


def main(log_dir):
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    result = {"started_local": time.strftime("%Y-%m-%d %H:%M:%S"), "caso2_sem_par": case_unpaired(log_dir)}
    result["caso1_pareado"] = case_paired(log_dir)
    result["ended_local"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (Path(log_dir) / "resultado.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        child(sys.argv[2])
    else:
        main(sys.argv[1])
