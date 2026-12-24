"""Shape mode's window above the Windows taskbar (P6-T68, DP339).

A window that fills the screen should have the taskbar go behind it, but on the PO's laptop the taskbar stayed. Held
above every other window it covers the taskbar, so it is held so while it is the active window, and only then: a
dialog, or another program gone to with Alt+Tab, is never hidden behind it. Only Windows needs this.
"""
from __future__ import annotations

import sys

TOPMOST, NOT_TOPMOST = -1, -2
KEEP = 0x0001 | 0x0002 | 0x0010   # its size, its place, and which window is active
EX_STYLE, EX_TOPMOST = -20, 0x8


def _user32():
    import ctypes
    from ctypes import wintypes

    u = ctypes.WinDLL("user32")   # this module's own, so its argument types are nobody else's
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    return u


def works() -> bool:
    """On Windows with a real screen: not in the tests, which have none."""
    from PySide6.QtGui import QGuiApplication

    return sys.platform == "win32" and QGuiApplication.platformName() == "windows"


def hold(window: int) -> None:
    _user32().SetWindowPos(window, TOPMOST, 0, 0, 0, 0, KEEP)


def let_go(window: int, front: int | None = None) -> None:
    """No longer held. Windows then puts it in front of every ordinary window, the one just gone to with them, so it is
    put behind that one: front, or the active window."""
    u = _user32()
    u.SetWindowPos(window, NOT_TOPMOST, 0, 0, 0, 0, KEEP)
    front = front or u.GetForegroundWindow()
    if front and front != window and not u.GetWindowLongW(front, EX_STYLE) & EX_TOPMOST:
        u.SetWindowPos(window, front, 0, 0, 0, 0, KEEP)
