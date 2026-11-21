import sys
from pathlib import Path
import numpy as np
from ultralytics import YOLO
from synthetic_images import FOLDER, groups

COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 150
MODEL = Path("data/training/run/weights/best.pt")
OPEN = FOLDER / "own_open.txt"


def main():
    checked = set((FOLDER / "checked.txt").read_text().split())
    test = {p.stem for p in Path("data/arena_test/images").glob("*.jpg")}
    parts = [[str(n) for n in g if str(n) not in checked and str(n) not in test] for g in groups()]
    parts = [g for g in parts if len(g) >= 20]
    chosen = []
    for g in parts:
        n = max(1, round(COUNT / len(parts)))
        chosen += [g[int(i)] for i in np.linspace(len(g) * 0.05, len(g) * 0.95, n)]
    chosen = sorted(set(chosen))
    model = YOLO(str(MODEL))
    for name in chosen:
        outcome = model.predict(str(FOLDER / "images" / f"{name}.jpg"), conf=0.3, imgsz=640, device=0, verbose=False)[0]
        text_lines = [f"{int(k)} {x:.5f} {y:.5f} {w:.5f} {h:.5f}" for k, (x, y, w, h) in zip(outcome.boxes.cls.tolist(), outcome.boxes.xywhn.tolist())]
        (FOLDER / "labels" / f"{name}.txt").write_text("\n".join(text_lines))
    OPEN.write_text("\n".join(chosen))
    print(f"{len(chosen)} images from {len(parts)} games pre-labeled")
    print("Now correct with: python correct.py --own")


if __name__ == "__main__":
    main()
