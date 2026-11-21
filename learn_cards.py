import ctypes
import time
import cv2
import numpy as np
from crki.deck import CARDS
from crki.emulator.window import WindowImage, fullscreen
from crki.vision.hand import OWN, _template
from crki.vision.card_names import readable, to_card
from crki.vision.layout import SLOTS, TEMPLATE_MARGIN, TEMPLATE_Y

NAMES = [to_card(k)[0] for k in CARDS]
keycode = ctypes.windll.user32.GetAsyncKeyState
CTRL, SHIFT = 0x11, 0x10
X, Z, Q = ord("X"), ord("Z"), ord("Q")
WINDOW = "Learn cards"


def pressed(code):
    return keycode(code) & 1


def held(code):
    return keycode(code) & 0x8000


def crop_bounds(raw):
    cols = np.where(raw.max(axis=(0, 2)) > 20)[0]
    if len(cols) and 550 <= cols[-1] + 1 - cols[0] <= 700:
        return int(cols[0]), int(cols[-1]) + 1
    return 656, 1264


def store(image, slot, name, form):
    nr = len(list(OWN.glob(f"{name}__{form}*.png")))
    file = OWN / (f"{name}__{form}.png" if nr == 0 else f"{name}__{form}_{nr}.png")
    cv2.imwrite(str(file), _template(image, slot))
    return file


def show(image, slot, message):
    parts = []
    for i, (x0, x1) in enumerate(SLOTS):
        part = cv2.resize(image[TEMPLATE_Y[0]:TEMPLATE_Y[1], x0 + TEMPLATE_MARGIN:x1 - TEMPLATE_MARGIN], None, fx=2, fy=2)
        color = (0, 255, 255) if i == slot else (120, 120, 120)
        cv2.rectangle(part, (0, 0), (part.shape[1] - 1, part.shape[0] - 1), color, 4 if i == slot else 1)
        cv2.putText(part, str(i + 1), (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        parts.append(part)
    top_pad = np.hstack(parts)
    text = np.zeros((230, top_pad.shape[1], 3), np.uint8)
    text_lines = [f"{i + 1}: {readable(n)}" for i, n in enumerate(NAMES)]
    for i, z in enumerate(text_lines):
        cv2.putText(text, z, (8 + (i // 4) * 260, 24 + (i % 4) * 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1)
    for i, z in enumerate(("Number = normal, Ctrl+number = evo, Shift+number = hero", "X = skip slot, Z = delete last, Q = quit", message)):
        cv2.putText(text, z, (8, 135 + i * 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255) if i < 2 else (0, 255, 255), 1)
    return np.vstack([top_pad, text])


def main():
    source = WindowImage()
    OWN.mkdir(parents=True, exist_ok=True)
    for code in [ord(str(i)) for i in range(1, 9)] + [X, Z, Q]:
        pressed(code)
    slot, saved, message = 0, [], "Ready: name the card in the yellow slot"
    cv2.namedWindow(WINDOW)
    while True:
        raw = source.screenshot()
        if raw is None:
            time.sleep(0.05)
            continue
        left, right = crop_bounds(raw)
        image = fullscreen(raw[:, left:right])
        if pressed(Q):
            break
        if pressed(X):
            slot, message = (slot + 1) % 4, "skipped"
        if pressed(Z):
            if saved:
                gone = saved.pop()
                gone.unlink(missing_ok=True)
                message = f"deleted: {gone.name}"
        for i in range(len(NAMES)):
            if pressed(ord(str(i + 1))):
                form = "evo" if held(CTRL) else "hero" if held(SHIFT) else ""
                file = store(image, slot, NAMES[i], form)
                saved.append(file)
                message = f"Slot {slot + 1}: {readable(NAMES[i])} {form} saved"
                slot = (slot + 1) % 4
        cv2.imshow(WINDOW, show(image, slot, message))
        cv2.waitKey(30)
    cv2.destroyAllWindows()
    print(f"{len(saved)} card images saved to {OWN}")


if __name__ == "__main__":
    main()
