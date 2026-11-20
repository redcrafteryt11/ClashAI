import shutil
import sys
from pathlib import Path
import yaml
from kuenstliche_bilder import ORDNER, klasse

QUELLE = Path(sys.argv[1] if len(sys.argv) > 1 else "daten/katacr_echt")
ZEIT = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9


def main():
    import time
    start = time.time()
    namen = yaml.safe_load((QUELLE / "ClashRoyale_detection.yaml").read_text())["names"]
    zuordnung = {i: klasse(n) for i, n in namen.items()}
    liste, neu = [], 0
    for bild in sorted(QUELLE.glob("*/**/*.jpg")):
        if "background" in bild.parts:
            continue
        label = bild.with_suffix(".txt")
        if not label.exists():
            continue
        name = "kcr_" + "_".join(bild.relative_to(QUELLE).with_suffix("").parts)
        liste.append(name)
        if (ORDNER / "labels" / f"{name}.txt").exists():
            continue
        zeilen = []
        for z in label.read_text().splitlines():
            t = z.split()
            if len(t) >= 5 and zuordnung.get(int(t[0])) is not None:
                zeilen.append(f"{zuordnung[int(t[0])]} {' '.join(t[1:5])}")
        shutil.copy(bild, ORDNER / "images" / f"{name}.jpg")
        (ORDNER / "labels" / f"{name}.txt").write_text("\n".join(zeilen))
        neu += 1
        if time.time() - start > ZEIT:
            print(f"Pause nach {neu} neuen Bildern")
            return
    (ORDNER / "katacr.txt").write_text("\n".join(liste))
    print(f"Fertig: {len(liste)} echte KataCR-Bilder, {neu} neu kopiert")


if __name__ == "__main__":
    main()
