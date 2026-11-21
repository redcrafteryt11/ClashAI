import io
import sys
import tarfile
from pathlib import Path
from trainieren import TRAIN, aufteilen
from crki.sehen.klassen_neu import NAMEN

ZIEL = Path("kaggle_paket.bin")
START = TRAIN / "lauf" / "weights" / "best.pt"


def main():
    TRAIN.mkdir(parents=True, exist_ok=True)
    aufteilen()
    listen = {teil: (TRAIN / teil).read_text().splitlines() for teil in ("train", "val")}
    dateien = {}
    for teil, pfade in listen.items():
        neu = []
        for pfad in pfade:
            bild = Path(pfad)
            dateien[bild.name] = bild
            neu.append(f"./images/{bild.name}")
        listen[teil] = neu
    yaml = "path: .\ntrain: train.txt\nval: val.txt\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMEN))
    def text(z, name, inhalt):
        daten = inhalt.encode()
        info = tarfile.TarInfo(name)
        info.size = len(daten)
        z.addfile(info, io.BytesIO(daten))

    with tarfile.open(ZIEL, "w") as z:
        text(z, "train.txt", "\n".join(listen["train"]))
        text(z, "val.txt", "\n".join(listen["val"]))
        text(z, "daten.yaml", yaml)
        if "--klein" in sys.argv:
            text(z, "klein.txt", "yolo11n")
        z.add(START, "start.pt")
        for i, (name, bild) in enumerate(dateien.items()):
            z.add(bild, f"images/{name}")
            label = bild.parent.parent / "labels" / f"{bild.stem}.txt"
            text(z, f"labels/{bild.stem}.txt", label.read_text() if label.exists() else "")
            if i % 2000 == 0:
                print(f"  {i}/{len(dateien)}")
    print(f"Fertig: {ZIEL} mit {len(dateien)} Bildern, {ZIEL.stat().st_size / 1e9:.1f} GB")


if __name__ == "__main__":
    main()
