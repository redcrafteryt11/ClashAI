import ctypes
from ctypes import wintypes
import time
import cv2
import dxcam

TITEL = "Google Play Games on PC Emulator"
GERAET = (1920, 1080)

user32 = ctypes.windll.user32
ctypes.windll.shcore.SetProcessDpiAwareness(2)


def vollbild(bild, ziel=(608, 1080)):
    interpolation = cv2.INTER_AREA if bild.shape[1] >= ziel[0] and bild.shape[0] >= ziel[1] else cv2.INTER_LINEAR
    return cv2.resize(bild, ziel, interpolation=interpolation)


def _fenster():
    hwnd = user32.FindWindowW(None, TITEL)
    if not hwnd:
        raise RuntimeError(f"Fenster '{TITEL}' nicht gefunden")
    return hwnd


def _bereich(hwnd):
    r = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, p.x + r.right, p.y + r.bottom


class FensterBild:
    def __init__(self):
        self.hwnd = _fenster()
        self.cam = dxcam.create(output_color="BGR")
        self.letztes = None
        self.warnung = 0.0
        self.region = None
        self.dauer = True

    def _starten(self, region):
        if self.region == region:
            return
        if self.region is not None:
            self.cam.stop()
        self.cam.start(region=region, target_fps=30, video_mode=False)
        self.region = region

    def screenshot(self):
        region = _bereich(self.hwnd)
        x1, y1, x2, y2 = region
        if x1 < 0 or y1 < 0 or x2 > self.cam.width or y2 > self.cam.height or x2 - x1 < 100:
            if time.time() - self.warnung > 3:
                print("Emulator-Fenster liegt nicht komplett auf dem Bildschirm, bitte verschieben")
                self.warnung = time.time()
            return None
        bild = None
        if self.dauer:
            try:
                self._starten(region)
                bild = self.cam.get_latest_frame()
            except Exception as fehler:
                print("Daueraufnahme geht nicht, nehme Einzelbilder:", fehler)
                self.dauer = False
                self.region = None
        if not self.dauer:
            try:
                bild = self.cam.grab(region=region)
            except ValueError:
                return self.letztes
        if bild is not None:
            self.letztes = cv2.resize(bild, GERAET, interpolation=cv2.INTER_AREA)
        return self.letztes
