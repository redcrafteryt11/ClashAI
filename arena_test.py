import shutil
import sys
from pathlib import Path
import cv2
import numpy as np
from kuenstliche_bilder import ORDNER, gruppen

ZIEL = Path("daten/arenatest")
ANZAHL = int(sys.argv[1]) if len(sys.argv) > 1 else 50


def gruen(name):
    bild = cv2.imread(str(ORDNER / "images" / f"{name}.jpg"))
    b, g, r = bild[200:600].reshape(-1, 3).mean(0)
    return g > r + 15 and g > b + 15


def main():
    (ZIEL / "images").mkdir(parents=True, exist_ok=True)
    (ZIEL / "labels").mkdir(parents=True, exist_ok=True)
    geprueft = set((ORDNER / "geprueft.txt").read_text().split())
    teile = [[n for n in g if str(n) not in geprueft] for g in gruppen()]
    teile = [g for g in teile if len(g) >= 20]
    gruene = [g for g in teile if gruen(g[len(g) // 2])]
    andere = [g for g in teile if g not in gruene]
    gruen_anteil = 0.3 if gruene and andere else (1.0 if gruene else 0.0)
    anteil = {id(g): (gruen_anteil if g in gruene else 1 - gruen_anteil) / len(gruene if g in gruene else andere) for g in teile}
    gewaehlt = []
    for g in teile:
        n = max(1, round(ANZAHL * anteil[id(g)]))
        gewaehlt += [g[int(i)] for i in np.linspace(len(g) * 0.1, len(g) * 0.9, n)]
    for n in gewaehlt:
        shutil.copy(ORDNER / "images" / f"{n}.jpg", ZIEL / "images" / f"{n}.jpg")
        label = ORDNER / "labels" / f"{n}.txt"
        (ZIEL / "labels" / f"{n}.txt").write_text(label.read_text() if label.exists() else "")
    print(f"{len(gewaehlt)} Testbilder aus {len(andere)} anderen und {len(gruene)} grünen Spielen")
    print("Jetzt korrigieren mit: python korrigieren.py --arena")


if __name__ == "__main__":
    main()
