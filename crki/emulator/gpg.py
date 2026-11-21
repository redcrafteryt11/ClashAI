import os
import shutil
import subprocess
import time
import winreg
import cv2
import numpy as np

REG_KEYS = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\GooglePlayGamesDeveloperEmulator",
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\GooglePlayGames",
)
PACKAGE = "com.supercell.clashroyale"


PATHS = (
    r"C:\Program Files\Google\Play Games Developer Emulator",
    r"C:\Program Files\Google\Play Games",
)


def _bases():
    for key in REG_KEYS:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                yield winreg.QueryValueEx(k, "InstallLocation")[0]
        except FileNotFoundError:
            pass
    yield from PATHS


def find_adb():
    for base in _bases():
        adb = os.path.join(base, "current", "emulator", "adb.exe")
        if os.path.isfile(adb):
            return adb
    adb = shutil.which("adb")
    if adb:
        return adb
    raise FileNotFoundError(
        "No adb.exe found. Install the Google Play Games Developer Emulator, "
        "the normal Google Play Games has no ADB."
    )


class Emulator:
    def __init__(self, serial="localhost:6520"):
        self.adb_path = find_adb()
        self.serial = serial

    def _adb(self, *args, binary=False, timeout=10):
        try:
            return subprocess.run([self.adb_path, *args], capture_output=True, text=not binary, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(args, -1, b"" if binary else "", "timeout")

    def _run(self, *args, binary=False, timeout=10):
        return self._adb("-s", self.serial, *args, binary=binary, timeout=timeout)

    def status(self):
        for line in self._adb("devices").stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == self.serial:
                return parts[1]
        return "not listed"

    def connect(self, attempts=10):
        self._adb("start-server", timeout=30)
        for i in range(attempts):
            r = self._adb("connect", self.serial)
            status = self.status()
            print(f"Attempt {i + 1}: {(r.stdout or r.stderr).strip()} | Status: {status}")
            if status == "device":
                return
            if status == "offline":
                self._adb("disconnect", self.serial)
            time.sleep(2)
        raise TimeoutError(f"No ADB connection to {self.serial}\n{self._adb('devices').stdout}")

    def screenshot(self):
        out = self._run("exec-out", "screencap", "-p", binary=True).stdout
        img = cv2.imdecode(np.frombuffer(out, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise RuntimeError("Screenshot failed")
        return img

    def play_area(self, img):
        cols = np.where(img.max(axis=(0, 2)) > 20)[0]
        return int(cols[0]), int(cols[-1]) + 1

    def tap(self, x, y):
        self._run("shell", "input", "tap", str(x), str(y))

    def drag(self, x1, y1, x2, y2, ms=150):
        self._run("shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(ms))

    def start_game(self):
        self._run("shell", "monkey", "-p", PACKAGE, "-c", "android.intent.category.LAUNCHER", "1")
