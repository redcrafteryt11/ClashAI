import shutil
import sys
from pathlib import Path
import cv2
import numpy as np
from synthetic_images import FOLDER, groups

TARGET = Path("data/arena_test")
COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 50


def green(name):
    image = cv2.imread(str(FOLDER / "images" / f"{name}.jpg"))
    b, g, r = image[200:600].reshape(-1, 3).mean(0)
    return g > r + 15 and g > b + 15


def main():
    (TARGET / "images").mkdir(parents=True, exist_ok=True)
    (TARGET / "labels").mkdir(parents=True, exist_ok=True)
    checked = set((FOLDER / "checked.txt").read_text().split())
    parts = [[n for n in g if str(n) not in checked] for g in groups()]
    parts = [g for g in parts if len(g) >= 20]
    greens = [g for g in parts if green(g[len(g) // 2])]
    others = [g for g in parts if g not in greens]
    green_share = 0.3 if greens and others else (1.0 if greens else 0.0)
    share = {id(g): (green_share if g in greens else 1 - green_share) / len(greens if g in greens else others) for g in parts}
    chosen = []
    for g in parts:
        n = max(1, round(COUNT * share[id(g)]))
        chosen += [g[int(i)] for i in np.linspace(len(g) * 0.1, len(g) * 0.9, n)]
    for n in chosen:
        shutil.copy(FOLDER / "images" / f"{n}.jpg", TARGET / "images" / f"{n}.jpg")
        label = FOLDER / "labels" / f"{n}.txt"
        (TARGET / "labels" / f"{n}.txt").write_text(label.read_text() if label.exists() else "")
    print(f"{len(chosen)} test images from {len(others)} other and {len(greens)} green games")
    print("Now correct with: python correct.py --arena")


if __name__ == "__main__":
    main()
