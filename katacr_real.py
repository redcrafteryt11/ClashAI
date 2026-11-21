import shutil
import sys
from pathlib import Path
import yaml
from synthetic_images import FOLDER, class_id

SOURCE = Path(sys.argv[1] if len(sys.argv) > 1 else "data/katacr_real")
TIME = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9


def main():
    import time
    start = time.time()
    names = yaml.safe_load((SOURCE / "ClashRoyale_detection.yaml").read_text())["names"]
    assignment = {i: class_id(n) for i, n in names.items()}
    entry_list, new = [], 0
    for image in sorted(SOURCE.glob("*/**/*.jpg")):
        if "background" in image.parts:
            continue
        label = image.with_suffix(".txt")
        if not label.exists():
            continue
        name = "kcr_" + "_".join(image.relative_to(SOURCE).with_suffix("").parts)
        entry_list.append(name)
        if (FOLDER / "labels" / f"{name}.txt").exists():
            continue
        text_lines = []
        for z in label.read_text().splitlines():
            t = z.split()
            if len(t) >= 5 and assignment.get(int(t[0])) is not None:
                text_lines.append(f"{assignment[int(t[0])]} {' '.join(t[1:5])}")
        shutil.copy(image, FOLDER / "images" / f"{name}.jpg")
        (FOLDER / "labels" / f"{name}.txt").write_text("\n".join(text_lines))
        new += 1
        if time.time() - start > TIME:
            print(f"Pause after {new} new images")
            return
    (FOLDER / "katacr.txt").write_text("\n".join(entry_list))
    print(f"Done: {len(entry_list)} real KataCR images, {new} newly copied")


if __name__ == "__main__":
    main()
