"""Windows desktop integration for Scar's tray launcher."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "Scar"
MUTEX_NAME = os.environ.get("SCAR_MUTEX_NAME", r"Local\ScarDesktopInstance")
ERROR_ALREADY_EXISTS = 183


def windows_available() -> bool:
    return os.name == "nt"


def startup_command() -> str:
    if getattr(sys, "frozen", False):
        parts = [sys.executable, "--background"]
    else:
        python = Path(sys.executable)
        pythonw = python.with_name("pythonw.exe")
        parts = [str(pythonw if pythonw.exists() else python),
                 str(Path(__file__).resolve().parents[1] / "launcher.py"), "--background"]
    return subprocess.list2cmdline(parts)


def startup_enabled() -> bool:
    if not windows_available():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, RUN_VALUE)
        return True
    except FileNotFoundError:
        return False


def set_startup(enabled: bool) -> None:
    if not windows_available():
        raise OSError("Windows startup is only available on Windows.")
    import winreg

    if enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, startup_command())
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, RUN_VALUE)
        except FileNotFoundError:
            pass


class SingleInstance:
    """Keep a named mutex handle open until the desktop process exits."""

    def __init__(self) -> None:
        self._handle = None
        self._kernel = None

    def acquire(self) -> bool:
        if self._handle is not None:
            return True
        if not windows_available():
            return True
        from ctypes import wintypes

        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        create = self._kernel.CreateMutexW
        create.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        create.restype = wintypes.HANDLE
        self._kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._kernel.CloseHandle.restype = wintypes.BOOL
        handle = create(None, False, MUTEX_NAME)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            self._kernel.CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def close(self) -> None:
        if self._handle is not None:
            self._kernel.CloseHandle(self._handle)
            self._handle = None

    def __enter__(self) -> SingleInstance:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
