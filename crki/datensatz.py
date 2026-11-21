import os
import time
import cv2
import numpy as np
from crki.sehen.klassen import KLASSEN
from crki.sehen.klassen_neu import NAMEN

ORDNER = "daten/datensatz"
Y0, Y1 = 54, 864
INDEX = {n: i for i, n in enumerate(NAMEN)}
RF_ZU_ROH = {}
for roh, rf, _ in KLASSEN:
    RF_ZU_ROH.setdefault(rf, roh)


REFERENZ = f"{ORDNER}/referenz.npy"


def spielbild(bild, ref):
    if ref is None:
        return True
    k = cv2.resize(cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY), (24, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = cv2.Sobel(k, cv2.CV_32F, 0, 1)
    k -= k.mean()
    n = np.linalg.norm(k)
    return n > 0 and float((k / n * ref).sum()) >= 0.45


class Sammler:
    def __init__(self, abstand=0.7):
        os.makedirs(f"{ORDNER}/images", exist_ok=True)
        os.makedirs(f"{ORDNER}/labels", exist_ok=True)
        with open(f"{ORDNER}/classes.txt", "w") as d:
            d.write("\n".join(NAMEN))
        self.abstand, self.letzter, self.anzahl = abstand, 0.0, 0
        self.ref = np.load(REFERENZ) if os.path.exists(REFERENZ) else None

    def speichern(self, bild, erkannt):
        jetzt = time.time()
        if jetzt - self.letzter < self.abstand:
            return
        self.letzter = jetzt
        name = str(int(jetzt * 1000))
        h, w = Y1 - Y0, bild.shape[1]
        if not spielbild(bild[Y0:Y1], self.ref):
            return
        cv2.imwrite(f"{ORDNER}/images/{name}.jpg", bild[Y0:Y1], [cv2.IMWRITE_JPEG_QUALITY, 95])
        zeilen = []
        for e, (x0, y0, x1, y1), _ in erkannt:
            roh = e.roh if hasattr(e, "roh") else RF_ZU_ROH.get(e.name)
            if roh not in INDEX:
                continue
            y0, y1 = max(y0 - Y0, 0), min(y1 - Y0, h)
            if y1 <= y0:
                continue
            zeilen.append(f"{INDEX[roh]} {(x0 + x1) / 2 / w:.5f} {(y0 + y1) / 2 / h:.5f} {(x1 - x0) / w:.5f} {(y1 - y0) / h:.5f}")
        with open(f"{ORDNER}/labels/{name}.txt", "w") as d:
            d.write("\n".join(zeilen))
        self.anzahl += 1
