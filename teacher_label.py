import sys
from pathlib import Path
from ultralytics import YOLO

FOLDER = Path("data/dataset")
TEACHER = FOLDER / "teacher"
MODEL = Path("data/model/teacher.pt")
TEST = Path("data/arena_test/images")
TTA = "--tta" in sys.argv
SIZE = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 640


def main():
    if not MODEL.exists():
        print(f"Missing {MODEL}: download best.pt of the teacher run from Kaggle and save it there")
        return
    if "--test" in sys.argv:
        box = YOLO(str(MODEL)).val(data="data/training/arena.yaml", imgsz=SIZE, augment=TTA, device=0, verbose=False, plots=False).box
        print(f"TEACHER (size {SIZE}, tta {TTA}) arena: mAP50 {box.map50:.3f}, mAP50-95 {box.map:.3f} (Beryx 4: 0.588 / 0.416)")
        return
    TEACHER.mkdir(exist_ok=True)
    checked = set((FOLDER / "checked.txt").read_text().split())
    redo = "--redo" in sys.argv
    if "--all" in sys.argv:
        names = [p.stem for p in sorted((FOLDER / "images").glob("*.jpg")) if p.stem.isdigit() and p.stem not in checked and not (TEST / p.name).exists()]
    else:
        from correct import select_pending
        names = select_pending()[0]
    images = [FOLDER / "images" / f"{n}.jpg" for n in names if redo or not (TEACHER / f"{n}.txt").exists()]
    print(f"Teacher labels {len(images)} images")
    model = YOLO(str(MODEL))
    step = 4 if TTA or SIZE > 640 else 32
    for i in range(0, len(images), step):
        part = images[i:i + step]
        for path, result in zip(part, model.predict([str(p) for p in part], imgsz=SIZE, augment=TTA, conf=0.25, iou=0.6, device=0, verbose=False)):
            rows = [f"{int(k)} {x:.5f} {y:.5f} {w:.5f} {h:.5f} {c:.3f}" for (x, y, w, h), k, c in zip(result.boxes.xywhn.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist())]
            (TEACHER / f"{path.stem}.txt").write_text("\n".join(rows))
        print(f"  {min(i + step, len(images))}/{len(images)}", end="\r")
    print(f"\nDone. Now: py correct.py --grid --hard, then py correct.py --review")


if __name__ == "__main__":
    main()
