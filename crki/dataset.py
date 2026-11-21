import os
import time
import cv2
import numpy as np
from crki.vision.classes import CLASSES
from crki.vision.classes_new import NAMES

FOLDER = "data/dataset"
Y0, Y1 = 54, 864
INDEX = {n: i for i, n in enumerate(NAMES)}
RF_TO_RAW = {}
for raw, rf, _ in CLASSES:
    RF_TO_RAW.setdefault(rf, raw)


REFERENCE = f"{FOLDER}/reference.npy"


def game_image(image, ref):
    if ref is None:
        return True
    k = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (24, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = cv2.Sobel(k, cv2.CV_32F, 0, 1)
    k -= k.mean()
    n = np.linalg.norm(k)
    return n > 0 and float((k / n * ref).sum()) >= 0.45


class Collector:
    def __init__(self, distance=0.7):
        os.makedirs(f"{FOLDER}/images", exist_ok=True)
        os.makedirs(f"{FOLDER}/labels", exist_ok=True)
        with open(f"{FOLDER}/classes.txt", "w") as d:
            d.write("\n".join(NAMES))
        self.distance, self.last, self.count = distance, 0.0, 0
        self.ref = np.load(REFERENCE) if os.path.exists(REFERENCE) else None

    def store(self, image, detected):
        now = time.time()
        if now - self.last < self.distance:
            return
        self.last = now
        name = str(int(now * 1000))
        h, w = Y1 - Y0, image.shape[1]
        if not game_image(image[Y0:Y1], self.ref):
            return
        cv2.imwrite(f"{FOLDER}/images/{name}.jpg", image[Y0:Y1], [cv2.IMWRITE_JPEG_QUALITY, 95])
        text_lines = []
        for e, (x0, y0, x1, y1), _ in detected:
            raw = e.raw if hasattr(e, "raw") else RF_TO_RAW.get(e.name)
            if raw not in INDEX:
                continue
            y0, y1 = max(y0 - Y0, 0), min(y1 - Y0, h)
            if y1 <= y0:
                continue
            text_lines.append(f"{INDEX[raw]} {(x0 + x1) / 2 / w:.5f} {(y0 + y1) / 2 / h:.5f} {(x1 - x0) / w:.5f} {(y1 - y0) / h:.5f}")
        with open(f"{FOLDER}/labels/{name}.txt", "w") as d:
            d.write("\n".join(text_lines))
        self.count += 1
