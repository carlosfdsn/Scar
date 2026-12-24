"""Register one Windows shortcut without recording other keystrokes."""

from __future__ import annotations

import ctypes
import queue
import threading
from ctypes import wintypes
from dataclasses import dataclass


DEFAULT_HOTKEY = "Ctrl+Alt+S"
MODIFIERS = {"ctrl": ("Ctrl", 0x0002), "alt": ("Alt", 0x0001),
             "shift": ("Shift", 0x0004)}
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_RECONFIGURE = 0x8001
WM_QUIT = 0x0012
HOTKEY_IDS = (0x5CA1, 0x5CA2)


@dataclass(frozen=True)
class Hotkey:
    label: str
    modifiers: int
    key: int


def parse_hotkey(value: str) -> Hotkey:
    parts = [part.strip().casefold() for part in value.split("+")]
    if len(parts) < 3 or any(not part for part in parts) or len(parts) != len(set(parts)):
        raise ValueError("Use two or three modifiers and one key, such as Ctrl+Alt+S.")
    modifiers = set(parts[:-1])
    if len(modifiers) < 2 or not modifiers.issubset(MODIFIERS):
        raise ValueError("Use at least two of Ctrl, Alt, and Shift.")
    key = parts[-1]
    if key == "space":
        key_label, virtual_key = "Space", 0x20
    elif len(key) == 1 and key.isascii() and key.isalnum():
        key_label, virtual_key = key.upper(), ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        number = int(key[1:])
        key_label, virtual_key = f"F{number}", 0x70 + number - 1
    else:
        raise ValueError("Choose Space, A-Z, 0-9, or F1-F12 as the key.")
    label = "+".join([MODIFIERS[name][0] for name in MODIFIERS if name in modifiers] + [key_label])
    flags = MOD_NOREPEAT | sum(MODIFIERS[name][1] for name in modifiers)
    return Hotkey(label, flags, virtual_key)


class HotkeyService:
    def __init__(self, shortcut: str, on_hotkey):
        self.shortcut = parse_hotkey(shortcut)
        self.on_hotkey = on_hotkey
        self._requests: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._active_id: int | None = None
        self._error: str | None = None
        self._lock = threading.Lock()

    def status(self) -> dict:
        with self._lock:
            return {"active": self._active_id is not None,
                    "shortcut": self.shortcut.label, "error": self._error}

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name="scar-hotkey", daemon=True)
        self._thread.start()
        if not self._ready.wait(5):
            raise RuntimeError("Windows hotkey service did not start.")

    def change(self, shortcut: str) -> str:
        proposed = parse_hotkey(shortcut)
        if self._thread_id is None or not self._thread or not self._thread.is_alive():
            raise RuntimeError("Windows hotkey service is unavailable.")
        reply: queue.Queue = queue.Queue(maxsize=1)
        self._requests.put((proposed, reply))
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.PostThreadMessageW.restype = wintypes.BOOL
        if not user32.PostThreadMessageW(self._thread_id, WM_RECONFIGURE, 0, 0):
            raise OSError("Could not update the Windows shortcut.")
        try:
            error = reply.get(timeout=5)
        except queue.Empty as exc:
            raise RuntimeError("Windows did not respond to the shortcut change.") from exc
        if error:
            raise OSError(error)
        return proposed.label

    def stop(self) -> None:
        if not self._thread or not self._thread.is_alive() or self._thread_id is None:
            return
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.PostThreadMessageW.restype = wintypes.BOOL
        user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self._thread.join(timeout=3)

    def _run(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        register = user32.RegisterHotKey
        register.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
        register.restype = wintypes.BOOL
        unregister = user32.UnregisterHotKey
        unregister.argtypes = (wintypes.HWND, ctypes.c_int)
        unregister.restype = wintypes.BOOL
        user32.GetMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT)
        user32.GetMessageW.restype = ctypes.c_int
        user32.PeekMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT)
        user32.PeekMessageW.restype = wintypes.BOOL
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        self._thread_id = kernel32.GetCurrentThreadId()
        try:
            self._install(register, unregister, self.shortcut)
            self._ready.set()
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == WM_HOTKEY and message.wParam == self._active_id:
                    self.on_hotkey()
                elif message.message == WM_RECONFIGURE:
                    while not self._requests.empty():
                        proposed, reply = self._requests.get_nowait()
                        reply.put(self._install(register, unregister, proposed))
        except Exception as exc:
            with self._lock:
                self._error = str(exc)
            self._ready.set()
        finally:
            if self._active_id is not None:
                unregister(None, self._active_id)
            with self._lock:
                self._active_id = None
            self._thread_id = None

    def _install(self, register, unregister, proposed: Hotkey) -> str | None:
        with self._lock:
            if self._active_id is not None and proposed == self.shortcut:
                return None
            next_id = HOTKEY_IDS[0] if self._active_id != HOTKEY_IDS[0] else HOTKEY_IDS[1]
            if not register(None, next_id, proposed.modifiers, proposed.key):
                code = ctypes.get_last_error()
                error = f"Shortcut unavailable (Windows error {code}). Choose another combination."
                if self._active_id is None:
                    self._error = error
                return error
            if self._active_id is not None:
                unregister(None, self._active_id)
            self._active_id = next_id
            self.shortcut = proposed
            self._error = None
            return None
