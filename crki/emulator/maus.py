import ctypes
import time
from ctypes import wintypes
from crki.emulator.fenster import GERAET, _bereich, _fenster

user32 = ctypes.windll.user32
LINKS_RUNTER, LINKS_HOCH = 0x0002, 0x0004


class MAUSEINGABE(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class EINGABE(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("mi", MAUSEINGABE)]


def _taste(flag):
    e = EINGABE(0, MAUSEINGABE(0, 0, 0, flag, 0, 0))
    if not user32.SendInput(1, ctypes.byref(e), ctypes.sizeof(EINGABE)):
        user32.mouse_event(flag, 0, 0, 0, 0)


class Maus:
    def __init__(self):
        self.hwnd = _fenster()

    def _bildschirm(self, x, y):
        l, o, r, u = _bereich(self.hwnd)
        return round(l + x * (r - l) / GERAET[0]), round(o + y * (u - o) / GERAET[1])

    def karte_legen(self, kx, ky, zx, zy):
        alt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(alt))
        t = time.perf_counter()
        ax, ay = self._bildschirm(kx, ky)
        bx, by = self._bildschirm(zx, zy)
        user32.SetCursorPos(ax, ay)
        _taste(LINKS_RUNTER)
        time.sleep(0.04)
        for i in range(1, 9):
            user32.SetCursorPos(round(ax + (bx - ax) * i / 8), round(ay + (by - ay) * i / 8))
            time.sleep(0.01)
        time.sleep(0.03)
        _taste(LINKS_HOCH)
        user32.SetCursorPos(alt.x, alt.y)
        return (time.perf_counter() - t) * 1000
