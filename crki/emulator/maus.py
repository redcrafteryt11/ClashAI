import ctypes
import time
from ctypes import wintypes
from crki.emulator.fenster import GERAET, _bereich, _fenster

user32 = ctypes.windll.user32
LINKS_RUNTER, LINKS_HOCH = 0x0002, 0x0004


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
        user32.mouse_event(LINKS_RUNTER, 0, 0, 0, 0)
        time.sleep(0.02)
        for i in range(1, 7):
            user32.SetCursorPos(round(ax + (bx - ax) * i / 6), round(ay + (by - ay) * i / 6))
            time.sleep(0.008)
        time.sleep(0.02)
        user32.mouse_event(LINKS_HOCH, 0, 0, 0, 0)
        user32.SetCursorPos(alt.x, alt.y)
        return (time.perf_counter() - t) * 1000
