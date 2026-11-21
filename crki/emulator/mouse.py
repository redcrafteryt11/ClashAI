import ctypes
import os
import time
from ctypes import wintypes
from crki.emulator.window import DEVICE, _region, _window

user32 = ctypes.windll.user32
LEFT_DOWN, LEFT_UP = 0x0002, 0x0004
METHOD = os.environ.get("CRKI_INPUT", "fast")


class MOUSE_INPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("mi", MOUSE_INPUT)]


def _key(flag):
    e = INPUT(0, MOUSE_INPUT(0, 0, 0, flag, 0, 0))
    if not user32.SendInput(1, ctypes.byref(e), ctypes.sizeof(INPUT)):
        user32.mouse_event(flag, 0, 0, 0, 0)


class Mouse:
    def __init__(self):
        self.hwnd = _window()

    def _screen(self, x, y):
        l, o, r, u = _region(self.hwnd)
        return round(l + x * (r - l) / DEVICE[0]), round(o + y * (u - o) / DEVICE[1])

    def place_card(self, kx, ky, zx, zy, kind=None):
        kind = kind or METHOD
        old = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(old))
        t = time.perf_counter()
        ax, ay = self._screen(kx, ky)
        bx, by = self._screen(zx, zy)
        if kind == "tap":
            self._tap(ax, ay)
            time.sleep(0.025)
            self._tap(bx, by)
        else:
            steps, hold, wait_s, end = {"fast": (2, 0.02, 0.01, 0.02), "mid": (4, 0.03, 0.01, 0.025), "drag": (8, 0.04, 0.01, 0.03)}[kind]
            user32.SetCursorPos(ax, ay)
            _key(LEFT_DOWN)
            time.sleep(hold)
            for i in range(1, steps + 1):
                user32.SetCursorPos(round(ax + (bx - ax) * i / steps), round(ay + (by - ay) * i / steps))
                time.sleep(wait_s)
            time.sleep(end)
            _key(LEFT_UP)
        user32.SetCursorPos(old.x, old.y)
        return (time.perf_counter() - t) * 1000

    def _tap(self, x, y):
        user32.SetCursorPos(x, y)
        _key(LEFT_DOWN)
        time.sleep(0.02)
        _key(LEFT_UP)
