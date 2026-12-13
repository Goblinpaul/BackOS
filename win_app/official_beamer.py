"""Is the official Beamer running on this PC? It listens on the same TCP 24820 / UDP 24821 as this app.

Only looks. Never closes, kills or changes anything: the answer feeds a warning and nothing else.
Everything that touches Windows is injectable, so the tests run with fakes.
"""

import ctypes
import logging
import os
import sys
from pathlib import Path
from typing import Callable, Iterable, Optional

import app_dir

LOGGER = logging.getLogger(__name__)

SYNCHRONIZE = 0x00100000
ERROR_ACCESS_DENIED = 5
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x2
OFFICIAL_EXE_NAME = "Beamer.exe"


def official_exe_path() -> Path:
    return app_dir.legacy_dir() / OFFICIAL_EXE_NAME


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def mutex_held(kernel32, last_error: Callable[[], int]) -> bool:
    """True when the official Beamer's single-instance mutex exists (access denied counts: it exists)."""
    handle = kernel32.OpenMutexW(SYNCHRONIZE, False, "Local\\" + app_dir.LEGACY_INSTANCE_NAME)
    error = last_error()
    if handle:
        kernel32.CloseHandle(handle)
        return True
    return error == ERROR_ACCESS_DENIED


def running_image_paths() -> Iterable[str]:
    """Full exe paths of the processes visible to this user. Any failure yields nothing."""
    class ENTRY(ctypes.Structure):
        _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong),
                    ("th32ProcessID", ctypes.c_ulong), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong),
                    ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", ctypes.c_ulong), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
    k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ENTRY)]
    k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ENTRY)]
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p,
                                               ctypes.POINTER(ctypes.c_ulong)]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    snapshot = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return
    try:
        entry = ENTRY()
        entry.dwSize = ctypes.sizeof(ENTRY)
        more = k32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.szExeFile.lower() == OFFICIAL_EXE_NAME.lower():
                handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, entry.th32ProcessID)
                if handle:
                    try:
                        buffer = ctypes.create_unicode_buffer(1024)
                        size = ctypes.c_ulong(len(buffer))
                        if k32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                            yield buffer.value
                    finally:
                        k32.CloseHandle(handle)
            more = k32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snapshot)


def official_beamer_running(kernel32=None, last_error: Optional[Callable[[], int]] = None,
                            image_paths: Optional[Callable[[], Iterable[str]]] = None,
                            exe_path: Optional[str] = None, own_exe: Optional[str] = None) -> bool:
    """True when the official Beamer (mutex Local\\Beamer.Receiver, or a process running from
    %LOCALAPPDATA%\\Beamer\\Beamer.exe) is up. Errors count as "not detected".

    When this app itself runs from that path (its exe swapped in place of the official one), the
    processes there are this app (a onefile build shows two), so only the mutex counts: this app
    never holds Local\\Beamer.Receiver."""
    try:
        if kernel32 is None:
            from kvm_bridge_win import _windows_kernel32
            kernel32 = _windows_kernel32()
        if mutex_held(kernel32, last_error or ctypes.get_last_error):
            return True
    except Exception:
        LOGGER.debug("Could not look for the official Beamer's mutex", exc_info=True)
    try:
        target = exe_path or str(official_exe_path())
        if own_exe is None:
            own_exe = sys.executable if getattr(sys, "frozen", False) else None
        if own_exe and _same_path(own_exe, target):
            return False
        for path in (image_paths or running_image_paths)():
            if _same_path(path, target):
                return True
    except Exception:
        LOGGER.debug("Could not list processes to look for the official Beamer", exc_info=True)
    return False
