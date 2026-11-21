import os
import time
import cv2
from crki.emulator.gpg import Emulator


def main():
    emu = Emulator()
    print("ADB:", emu.adb_path)
    emu.connect()
    print("Connected to", emu.serial)
    os.makedirs("data/screenshots", exist_ok=True)
    start = time.time()
    img = emu.screenshot()
    print(f"Screenshot {img.shape[1]}x{img.shape[0]} in {time.time() - start:.2f}s")
    path = f"data/screenshots/{int(time.time())}.png"
    cv2.imwrite(path, img)
    print("Saved:", path)


if __name__ == "__main__":
    main()
