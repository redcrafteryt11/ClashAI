import os
import time
import cv2
from crki.emulator.gpg import Emulator


def main():
    emu = Emulator()
    print("ADB:", emu.adb_path)
    emu.connect()
    print("Verbunden mit", emu.serial)
    os.makedirs("daten/screenshots", exist_ok=True)
    start = time.time()
    img = emu.screenshot()
    print(f"Screenshot {img.shape[1]}x{img.shape[0]} in {time.time() - start:.2f}s")
    path = f"daten/screenshots/{int(time.time())}.png"
    cv2.imwrite(path, img)
    print("Gespeichert:", path)


if __name__ == "__main__":
    main()
