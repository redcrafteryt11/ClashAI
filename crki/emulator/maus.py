import ctypes
import os
import time
from ctypes import wintypes
from crki.emulator.fenster import GERAET, _bereich, _fenster

user32 = ctypes.windll.user32
LINKS_RUNTER, LINKS_HOCH = 0x0002, 0x0004
ART = os.environ.get("CRKI_EINGABE", "schnell")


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

    def karte_legen(self, kx, ky, zx, zy, art=None):
        art = art or ART
        alt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(alt))
        t = time.perf_counter()
        ax, ay = self._bildschirm(kx, ky)
        bx, by = self._bildschirm(zx, zy)
        if art == "tippen":
            self._tippen(ax, ay)
            time.sleep(0.025)
            self._tippen(bx, by)
        else:
            schritte, halten, warten, ende = {"schnell": (2, 0.02, 0.01, 0.02), "mittel": (4, 0.03, 0.01, 0.025), "drag": (8, 0.04, 0.01, 0.03)}[art]
            user32.SetCursorPos(ax, ay)
            _taste(LINKS_RUNTER)
            time.sleep(halten)
            for i in range(1, schritte + 1):
                user32.SetCursorPos(round(ax + (bx - ax) * i / schritte), round(ay + (by - ay) * i / schritte))
                time.sleep(warten)
            time.sleep(ende)
            _taste(LINKS_HOCH)
        user32.SetCursorPos(alt.x, alt.y)
        return (time.perf_counter() - t) * 1000

    def _tippen(self, x, y):
        user32.SetCursorPos(x, y)
        _taste(LINKS_RUNTER)
        time.sleep(0.02)
        _taste(LINKS_HOCH)
