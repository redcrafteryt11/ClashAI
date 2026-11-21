import io
import sys
import tarfile
from pathlib import Path
from train_model import TRAIN, split_games
from crki.vision.classes_new import NAMES

TARGET = Path("kaggle_package.bin")
START = TRAIN / "run" / "weights" / "best.pt"


def main():
    TRAIN.mkdir(parents=True, exist_ok=True)
    split_games()
    lists = {part: (TRAIN / part).read_text().splitlines() for part in ("train", "val")}
    files = {}
    for part, paths in lists.items():
        new = []
        for fpath in paths:
            image = Path(fpath)
            files[image.name] = image
            new.append(f"./images/{image.name}")
        lists[part] = new
    yaml = "path: .\ntrain: train.txt\nval: val.txt\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMES))
    def text(z, name, content):
        data = content.encode()
        info = tarfile.TarInfo(name)
        info.size = len(data)
        z.addfile(info, io.BytesIO(data))

    with tarfile.open(TARGET, "w") as z:
        text(z, "train.txt", "\n".join(lists["train"]))
        text(z, "val.txt", "\n".join(lists["val"]))
        text(z, "data.yaml", yaml)
        if "--small" in sys.argv:
            text(z, "small.txt", "yolo11n")
        if "--big" in sys.argv:
            text(z, "big.txt", "yolo11m")
        if "--teacher" in sys.argv:
            text(z, "teacher.txt", "yolo11x")
        z.add(START, "start.pt")
        for i, (name, image) in enumerate(files.items()):
            z.add(image, f"images/{name}")
            label = image.parent.parent / "labels" / f"{image.stem}.txt"
            text(z, f"labels/{image.stem}.txt", label.read_text() if label.exists() else "")
            if i % 2000 == 0:
                print(f"  {i}/{len(files)}")
    print(f"Done: {TARGET} with {len(files)} images, {TARGET.stat().st_size / 1e9:.1f} GB")


if __name__ == "__main__":
    main()
