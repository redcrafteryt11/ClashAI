import random
import shutil
import sys
from pathlib import Path
import cv2
import numpy as np

FOLDER = Path("data/dataset")
GONE = FOLDER / "rejected"
REFERENCE = FOLDER / "reference.npy"
LIMIT = 0.45


def feature(image):
    k = cv2.resize(image, (24, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = cv2.Sobel(k, cv2.CV_32F, 0, 1)
    k -= k.mean()
    n = np.linalg.norm(k)
    return k / n if n else k


def reference():
    if REFERENCE.exists():
        return np.load(REFERENCE)
    names = [n for n in (FOLDER / "checked.txt").read_text().split() if n.isdigit()]
    random.Random(0).shuffle(names)
    images = [cv2.imread(str(FOLDER / "images" / f"{n}.jpg"), cv2.IMREAD_GRAYSCALE) for n in names[:300]]
    ref = np.median(np.stack([feature(b) for b in images if b is not None]), 0)
    ref /= np.linalg.norm(ref)
    np.save(REFERENCE, ref)
    return ref


def worth(image, ref):
    return float((feature(image) * ref).sum())


def main():
    ref = reference()
    done = set((FOLDER / "checked.txt").read_text().split())
    pending = sorted(p for p in (FOLDER / "images").glob("*.jpg") if p.stem.isdigit() and p.stem not in done)
    start_i, end_i = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, len(pending))
    GONE.mkdir(exist_ok=True)
    gone = 0
    for p in pending[start_i:end_i]:
        image = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if image is not None and worth(image, ref) >= LIMIT:
            continue
        shutil.move(str(p), GONE / p.name)
        label = FOLDER / "labels" / f"{p.stem}.txt"
        if label.exists():
            shutil.move(str(label), GONE / label.name)
        gone += 1
    print(f"{gone} of {len(pending[start_i:end_i])} images moved to {GONE}")


if __name__ == "__main__":
    main()
