import ctypes
from ctypes import wintypes
import time
import cv2
import dxcam

TITLE = "Google Play Games on PC Emulator"
DEVICE = (1920, 1080)

user32 = ctypes.windll.user32
ctypes.windll.shcore.SetProcessDpiAwareness(2)


def fullscreen(image, goal=(608, 1080)):
    interpolation = cv2.INTER_AREA if image.shape[1] >= goal[0] and image.shape[0] >= goal[1] else cv2.INTER_LINEAR
    return cv2.resize(image, goal, interpolation=interpolation)


def _window():
    hwnd = user32.FindWindowW(None, TITLE)
    if not hwnd:
        raise RuntimeError(f"Window '{TITLE}' not found")
    return hwnd


def _region(hwnd):
    r = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, p.x + r.right, p.y + r.bottom


class WindowImage:
    def __init__(self):
        self.hwnd = _window()
        self.cam = dxcam.create(output_color="BGR")
        self.last_item = None
        self.warning = 0.0
        self.region = None
        self.duration = True

    def _start(self, region):
        if self.region == region:
            return
        if self.region is not None:
            self.cam.stop()
        self.cam.start(region=region, target_fps=30, video_mode=False)
        self.region = region

    def screenshot(self):
        region = _region(self.hwnd)
        x1, y1, x2, y2 = region
        if x1 < 0 or y1 < 0 or x2 > self.cam.width or y2 > self.cam.height or x2 - x1 < 100:
            if time.time() - self.warning > 3:
                print("Emulator window is not fully on screen, please move it")
                self.warning = time.time()
            return None
        image = None
        if self.duration:
            try:
                self._start(region)
                image = self.cam.get_latest_frame()
            except Exception as error:
                print("Continuous capture failed, using single frames:", error)
                self.duration = False
                self.region = None
        if not self.duration:
            try:
                image = self.cam.grab(region=region)
            except ValueError:
                return self.last_item
        if image is not None:
            self.last_item = cv2.resize(image, DEVICE, interpolation=cv2.INTER_AREA)
        return self.last_item
