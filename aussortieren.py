import random
import shutil
import sys
from pathlib import Path
import cv2
import numpy as np

ORDNER = Path("daten/datensatz")
WEG = ORDNER / "aussortiert"
REFERENZ = ORDNER / "referenz.npy"
GRENZE = 0.45


def merkmal(bild):
    k = cv2.resize(bild, (24, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = cv2.Sobel(k, cv2.CV_32F, 0, 1)
    k -= k.mean()
    n = np.linalg.norm(k)
    return k / n if n else k


def referenz():
    if REFERENZ.exists():
        return np.load(REFERENZ)
    namen = [n for n in (ORDNER / "geprueft.txt").read_text().split() if n.isdigit()]
    random.Random(0).shuffle(namen)
    bilder = [cv2.imread(str(ORDNER / "images" / f"{n}.jpg"), cv2.IMREAD_GRAYSCALE) for n in namen[:300]]
    ref = np.median(np.stack([merkmal(b) for b in bilder if b is not None]), 0)
    ref /= np.linalg.norm(ref)
    np.save(REFERENZ, ref)
    return ref


def wert(bild, ref):
    return float((merkmal(bild) * ref).sum())


def main():
    ref = referenz()
    fertig = set((ORDNER / "geprueft.txt").read_text().split())
    offen = sorted(p for p in (ORDNER / "images").glob("*.jpg") if p.stem.isdigit() and p.stem not in fertig)
    von, bis = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, len(offen))
    WEG.mkdir(exist_ok=True)
    weg = 0
    for p in offen[von:bis]:
        bild = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if bild is not None and wert(bild, ref) >= GRENZE:
            continue
        shutil.move(str(p), WEG / p.name)
        label = ORDNER / "labels" / f"{p.stem}.txt"
        if label.exists():
            shutil.move(str(label), WEG / label.name)
        weg += 1
    print(f"{weg} von {len(offen[von:bis])} Bildern aussortiert nach {WEG}")


if __name__ == "__main__":
    main()
