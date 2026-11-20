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


PFADE = (
    r"C:\Program Files\Google\Play Games Developer Emulator",
    r"C:\Program Files\Google\Play Games",
)


def _basen():
    for key in REG_KEYS:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                yield winreg.QueryValueEx(k, "InstallLocation")[0]
        except FileNotFoundError:
            pass
    yield from PFADE


def find_adb():
    for base in _basen():
        adb = os.path.join(base, "current", "emulator", "adb.exe")
        if os.path.isfile(adb):
            return adb
    adb = shutil.which("adb")
    if adb:
        return adb
    raise FileNotFoundError(
        "Kein adb.exe gefunden. Installiere den Google Play Games Developer Emulator, "
        "das normale Google Play Games bringt kein ADB mit."
    )


class Emulator:
    def __init__(self, serial="localhost:6520"):
        self.adb_path = find_adb()
        self.serial = serial

    def _adb(self, *args, binary=False, timeout=10):
        try:
            return subprocess.run([self.adb_path, *args], capture_output=True, text=not binary, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(args, -1, b"" if binary else "", "Zeitüberschreitung")

    def _run(self, *args, binary=False, timeout=10):
        return self._adb("-s", self.serial, *args, binary=binary, timeout=timeout)

    def status(self):
        for zeile in self._adb("devices").stdout.splitlines():
            teile = zeile.split()
            if len(teile) >= 2 and teile[0] == self.serial:
                return teile[1]
        return "nicht gelistet"

    def connect(self, versuche=10):
        self._adb("start-server", timeout=30)
        for i in range(versuche):
            r = self._adb("connect", self.serial)
            status = self.status()
            print(f"Versuch {i + 1}: {(r.stdout or r.stderr).strip()} | Status: {status}")
            if status == "device":
                return
            if status == "offline":
                self._adb("disconnect", self.serial)
            time.sleep(2)
        raise TimeoutError(f"Keine ADB-Verbindung zu {self.serial}\n{self._adb('devices').stdout}")

    def screenshot(self):
        out = self._run("exec-out", "screencap", "-p", binary=True).stdout
        img = cv2.imdecode(np.frombuffer(out, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise RuntimeError("Screenshot fehlgeschlagen")
        return img

    def spielbereich(self, img):
        spalten = np.where(img.max(axis=(0, 2)) > 20)[0]
        return int(spalten[0]), int(spalten[-1]) + 1

    def tap(self, x, y):
        self._run("shell", "input", "tap", str(x), str(y))

    def drag(self, x1, y1, x2, y2, ms=150):
        self._run("shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(ms))

    def start_game(self):
        self._run("shell", "monkey", "-p", PACKAGE, "-c", "android.intent.category.LAUNCHER", "1")
