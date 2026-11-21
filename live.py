import ctypes
import os
import time
import cv2
from crki.emulator.gpg import Emulator
from crki.emulator.window import WindowImage, fullscreen
from crki.vision.hand import HandDetector, elixir

WINDOW = "ClashRoyaleKI Live"
F8, F10 = 0x77, 0x79
keycode = ctypes.windll.user32.GetAsyncKeyState


def pressed(code):
    return keycode(code) & 1


def main():
    emu = Emulator()
    emu.connect()
    source = WindowImage()
    os.makedirs("data/screenshots", exist_ok=True)
    pressed(F8), pressed(F10)
    print("F8 = save image, F10 = quit (also works while you play in the emulator)")
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    images, start, fps, saved = 0, time.time(), 0.0, 0
    vl, tally, detected, elix = HandDetector(), 0, [], 0.0
    while True:
        raw = source.screenshot()
        if raw is None:
            continue
        image = fullscreen(raw)
        images += 1
        if time.time() - start >= 1:
            fps, images, start = images / (time.time() - start), 0, time.time()
        if pressed(F8):
            fpath = f"data/screenshots/{int(time.time() * 1000)}.png"
            cv2.imwrite(fpath, raw)
            saved += 1
            print("Saved:", fpath)
        if tally % 3 == 0:
            detected, elix = vl.hand(image), elixir(image)
        tally += 1
        display = image.copy()
        cv2.putText(display, f"{fps:.0f} images/s  saved: {saved}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(display, f"Elixir: {elix}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)
        for i, (name, worth, ok, form) in enumerate(detected):
            color = (0, 255, 0) if ok else (0, 0, 255)
            cv2.putText(display, f"{i + 1}: {name or '?'} {worth:.2f}", (10, 95 + i * 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.imshow(WINDOW, display)
        cv2.waitKey(1)
        if pressed(F10):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
