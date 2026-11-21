import ctypes
import time
import cv2
from crki.dataset import Collector
from crki.emulator.window import WindowImage, fullscreen
from crki.emulator.gpg import Emulator
from crki.vision.units import UnitDetector

F8, F10 = 0x77, 0x79
keycode = ctypes.windll.user32.GetAsyncKeyState
WINDOW = "Collect"


def main():
    emu = Emulator()
    emu.connect()
    source, detector, collector = WindowImage(), UnitDetector(), Collector(1.0)
    keycode(F8), keycode(F10)
    print("F8 = collecting on/off, F10 = quit. Also works for replays and TV Royale.")
    running = False
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    while not keycode(F10) & 1:
        if keycode(F8) & 1:
            running = not running
            print("Collecting", "ON" if running else "OFF")
        raw = source.screenshot()
        if raw is None:
            continue
        image = fullscreen(raw)
        detected = detector.detect(image)
        if running:
            collector.store(image, detected)
        display = image.copy()
        for e, box, _ in detected:
            cv2.rectangle(display, box[:2], box[2:], (0, 255, 255), 2)
            cv2.putText(display, e.name, (box[0], box[1] - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        cv2.putText(display, f"Collecting {'ON' if running else 'OFF'}  images: {collector.count}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if running else (0, 0, 255), 2)
        cv2.imshow(WINDOW, display)
        cv2.waitKey(1)
        time.sleep(0.05)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
