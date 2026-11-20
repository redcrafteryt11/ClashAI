import sys
from pathlib import Path
import numpy as np
from ultralytics import YOLO
from kuenstliche_bilder import ORDNER, gruppen

ANZAHL = int(sys.argv[1]) if len(sys.argv) > 1 else 150
MODELL = Path("daten/training/lauf/weights/best.pt")
OFFEN = ORDNER / "eigene_offen.txt"


def main():
    geprueft = set((ORDNER / "geprueft.txt").read_text().split())
    test = {p.stem for p in Path("daten/arenatest/images").glob("*.jpg")}
    teile = [[str(n) for n in g if str(n) not in geprueft and str(n) not in test] for g in gruppen()]
    teile = [g for g in teile if len(g) >= 20]
    gewaehlt = []
    for g in teile:
        n = max(1, round(ANZAHL / len(teile)))
        gewaehlt += [g[int(i)] for i in np.linspace(len(g) * 0.05, len(g) * 0.95, n)]
    gewaehlt = sorted(set(gewaehlt))
    modell = YOLO(str(MODELL))
    for name in gewaehlt:
        ergebnis = modell.predict(str(ORDNER / "images" / f"{name}.jpg"), conf=0.3, imgsz=640, device=0, verbose=False)[0]
        zeilen = [f"{int(k)} {x:.5f} {y:.5f} {w:.5f} {h:.5f}" for k, (x, y, w, h) in zip(ergebnis.boxes.cls.tolist(), ergebnis.boxes.xywhn.tolist())]
        (ORDNER / "labels" / f"{name}.txt").write_text("\n".join(zeilen))
    OFFEN.write_text("\n".join(gewaehlt))
    print(f"{len(gewaehlt)} Bilder aus {len(teile)} Spielen vorbeschriftet")
    print("Jetzt korrigieren mit: python korrigieren.py --eigene")


if __name__ == "__main__":
    main()
