"""Which program is listening on a port? Used only to explain a failed bind; any error gives None.

Windows reads the kernel's listener tables (GetExtendedTcpTable / GetExtendedUdpTable, iphlpapi) and
turns the owning PID into an exe path. macOS asks lsof. Reading only: nothing is closed or changed.
The parts that touch the system are arguments, so the tests run with fakes.
"""

from __future__ import annotations

import logging
import ntpath
import os
import socket
import struct
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Optional

LOGGER = logging.getLogger(__name__)

AF_INET = 2
AF_INET6 = 23
TCP_TABLE_OWNER_PID_LISTENER = 3
UDP_TABLE_OWNER_PID = 1
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
OFFICIAL_EXE = ("Beamer", "Beamer.exe")  # %LOCALAPPDATA%\Beamer\Beamer.exe
LSOF_TIMEOUT_SECONDS = 1.5


@dataclass(frozen=True)
class PortOwner:
    pid: int
    name: str                 # exe file name or command name; "" when unknown
    path: Optional[str] = None

    def label(self) -> str:
        """What the person reads: the program's name and PID, or just the PID."""
        return f"{self.name} (PID {self.pid})" if self.name else f"PID {self.pid}"

    def is_official_beamer(self, own_exe: Optional[str] = None) -> bool:
        """The official install, %LOCALAPPDATA%\\Beamer\\Beamer.exe. Windows only: a path is needed.

        When this app itself runs from that path (its exe was swapped in place of the official one),
        a process there is a copy of this app, not the official Beamer: the answer is False."""
        base = os.environ.get("LOCALAPPDATA")
        if not self.path or not base:
            return False
        official = ntpath.join(base, *OFFICIAL_EXE)
        if own_exe is None:
            own_exe = own_frozen_exe()
        if own_exe and _same_path(own_exe, official):
            return False
        return _same_path(self.path, official)


def own_frozen_exe() -> Optional[str]:
    """This app's exe when it runs as a built exe (PyInstaller); None from source."""
    return sys.executable if getattr(sys, "frozen", False) else None


def _same_path(a: str, b: str) -> bool:
    """Windows path rules on every platform (the official install only exists on Windows; with
    os.path the Mac would keep the case and the backslashes and never match)."""
    return ntpath.normcase(ntpath.normpath(a)) == ntpath.normcase(ntpath.normpath(b))


# -- Windows -----------------------------------------------------------------------------------

def parse_pids(table: bytes, protocol: str, port: int) -> list:
    """PIDs listening on `port` in a MIB_TCPTABLE_OWNER_PID / MIB_UDPTABLE_OWNER_PID buffer;
    "tcp6" / "udp6" read the MIB_TCP6TABLE_OWNER_PID / MIB_UDP6TABLE_OWNER_PID layouts."""
    if protocol == "tcp":
        row, port_at, pid_at = 24, 2, 5   # state, laddr, lport, raddr, rport, pid
    elif protocol == "udp":
        row, port_at, pid_at = 12, 1, 2   # laddr, lport, pid
    elif protocol == "tcp6":
        row, port_at, pid_at = 56, 5, 13  # addr[16], scope, lport, raddr[16], scope, rport, state, pid
    else:
        row, port_at, pid_at = 28, 5, 6   # addr[16], scope, lport, pid
    (count,) = struct.unpack_from("<I", table, 0)
    found = []
    for index in range(count):
        fields = struct.unpack_from("<" + "I" * (row // 4), table, 4 + index * row)
        if socket.ntohs(fields[port_at] & 0xFFFF) == port:
            found.append(fields[pid_at])
    return found


def _windows_table(protocol: str) -> Optional[bytes]:
    import ctypes
    from ctypes import wintypes

    iphlpapi = ctypes.WinDLL("iphlpapi")
    family = AF_INET6 if protocol.endswith("6") else AF_INET
    function = iphlpapi.GetExtendedTcpTable if protocol.startswith("tcp") else iphlpapi.GetExtendedUdpTable
    function.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
                         wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    kind = TCP_TABLE_OWNER_PID_LISTENER if protocol.startswith("tcp") else UDP_TABLE_OWNER_PID
    size = wintypes.DWORD(0)
    function(None, ctypes.byref(size), False, family, kind, 0)  # asks for the size
    for _ in range(3):  # the table can grow between the two calls
        buffer = ctypes.create_string_buffer(size.value + 4096)
        size = wintypes.DWORD(len(buffer))
        if function(buffer, ctypes.byref(size), False, family, kind, 0) == 0:
            return buffer.raw[:size.value]
    return None


def _windows_process_path(pid: int) -> Optional[str]:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buffer))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return None
    finally:
        kernel32.CloseHandle(handle)


def _windows_owner(port: int, protocol: str, table: Callable, process_path: Callable) -> Optional[PortOwner]:
    pids = []
    data = table(protocol)
    if data:
        pids = parse_pids(data, protocol, port)
    if not pids:
        # A listener on [::] is only in the IPv6 table. Nothing there is not an error.
        try:
            data = table(protocol + "6")
            pids = parse_pids(data, protocol + "6", port) if data else []
        except Exception:
            LOGGER.debug("Could not read the IPv6 table", exc_info=True)
    if not pids:
        return None
    pid = pids[0]
    path = None
    try:
        path = process_path(pid)
    except Exception:
        LOGGER.debug("Could not read the exe path of the process on port %s", port, exc_info=True)
    return PortOwner(pid, os.path.basename(path.replace("\\", "/")) if path else "", path or None)


# -- macOS / Linux -----------------------------------------------------------------------------

def parse_lsof(output: str) -> Optional[PortOwner]:
    """First process in `lsof -Fpc` output: lines `p<pid>` then `c<command>`."""
    pid, name = None, ""
    for line in output.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            if pid is not None:
                break
            pid = int(line[1:])
        elif line.startswith("c") and pid is not None and not name:
            name = line[1:]
    return PortOwner(pid, name) if pid is not None else None


def _lsof(args: list) -> Optional[str]:
    done = subprocess.run(["lsof", *args], capture_output=True, text=True, timeout=LSOF_TIMEOUT_SECONDS)
    return done.stdout


def _unix_owner(port: int, protocol: str, lsof: Callable) -> Optional[PortOwner]:
    # `-iTCP:port` without a 4/6 flag matches IPv4 and IPv6 listeners alike (lsof docs; HERDADO, nao remedido: sem Mac aqui).
    selector = f"-iTCP:{port}" if protocol == "tcp" else f"-iUDP:{port}"
    args = ["-nP", selector] + (["-sTCP:LISTEN"] if protocol == "tcp" else []) + ["-Fpc"]
    return parse_lsof(lsof(args) or "")


# -- entry point -------------------------------------------------------------------------------

def find_owner(port: int, protocol: str = "tcp", *, platform: Optional[str] = None,
               windows_table: Optional[Callable] = None, process_path: Optional[Callable] = None,
               lsof: Optional[Callable] = None) -> Optional[PortOwner]:
    """The program listening on `port` ("tcp" or "udp"), or None when unknown or on any error."""
    try:
        if protocol not in ("tcp", "udp"):
            return None
        platform = platform or sys.platform
        if platform == "win32":
            return _windows_owner(port, protocol, windows_table or _windows_table,
                                  process_path or _windows_process_path)
        if platform == "darwin":
            return _unix_owner(port, protocol, lsof or _lsof)
        return None
    except Exception:
        LOGGER.debug("Could not tell who uses port %s", port, exc_info=True)
        return None
