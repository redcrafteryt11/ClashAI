import json
import sys
import time
from pathlib import Path
from ultralytics import YOLO
from crki.vision.classes_new import NAMES
from build_site import main as build_site

TRAIN = Path("data/training").resolve()
ARENA = Path("data/arena_test").resolve()
TARGET = Path("data/model/benchmarks.json")
BERYX = "data/training/run/weights/last.pt"
TEACHER = "data/model/teacher.pt"
CONFIGS = (
    ("Beryx 4", "B4", BERYX, 640, False),
    ("Beryx 4 TTA", "B4 TTA", BERYX, 640, True),
    ("Beryx 4.1 Teacher", "T", TEACHER, 640, False),
    ("Beryx 4.1 Teacher TTA", "T TTA", TEACHER, 640, True),
    ("Beryx 4.1 Teacher 960", "T 960", TEACHER, 960, False),
    ("Beryx 4.1 Teacher TTA 960", "T TTA 960", TEACHER, 960, True),
)


def arena_yaml():
    names = sorted(set((ARENA / "checked.txt").read_text().split()))
    (TRAIN / "arena_val").write_text("\n".join(str(ARENA / "images" / f"{n}.jpg") for n in names))
    yaml = TRAIN / "arena.yaml"
    yaml.write_text(f"train: {TRAIN / 'arena_val'}\nval: {TRAIN / 'arena_val'}\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMES)))
    return yaml, len(names)


def measure(path, size, tta, yaml):
    result = YOLO(path).val(data=str(yaml), imgsz=size, augment=tta, batch=4 if size > 640 else 8, device=0, verbose=False, plots=False)
    box = result.box
    return {
        "map50": round(float(box.map50), 3),
        "map5095": round(float(box.map), 3),
        "recall": round(float(box.mr), 3),
        "precision": round(float(box.mp), 3),
        "ms": round(float(result.speed["inference"]), 1),
        "classes": {NAMES[int(k)]: round(float(a), 3) for k, a in zip(box.ap_class_index, box.ap50)},
    }


def configs():
    if "--model" not in sys.argv:
        return CONFIGS
    path = sys.argv[sys.argv.index("--model") + 1]
    name = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else Path(path).stem
    size = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 640
    return ((name, name, path, size, "--tta" in sys.argv),)


def main():
    yaml, count = arena_yaml()
    saved = json.loads(TARGET.read_text()) if TARGET.exists() else []
    redo = "--redo" in sys.argv or "--model" in sys.argv
    for name, short, path, size, tta in configs():
        if not Path(path).exists():
            print(f"{name}: {path} missing, skipped")
            continue
        old = next((e for e in saved if e["name"] == name), None)
        if old and old["images"] == count and not redo:
            print(f"{name}: already measured on {count} images")
            continue
        print(f"Measuring {name} on {count} arena images ...")
        entry = {"name": name, "short": short, "model": path, "size": size, "tta": tta, "date": time.strftime("%Y-%m-%d"), "images": count, **measure(path, size, tta, yaml)}
        saved = [e for e in saved if e["name"] != name] + [entry]
        TARGET.write_text(json.dumps(saved, indent=1))
    print(f"\n{'Model':<28}{'mAP50':>7}{'finds':>7}{'real':>7}{'ms':>7}")
    for e in saved:
        print(f"{e['name']:<28}{e['map50']:>7.0%}{e['recall']:>7.0%}{e['precision']:>7.0%}{e['ms']:>7.0f}")
    teachers = [e for e in saved if "Teacher" in e["name"]]
    if teachers:
        best = max(teachers, key=lambda e: e["map50"])
        flags = (" --tta" if best["tta"] else "") + (f" --size {best['size']}" if best["size"] != 640 else "")
        print(f"\nBest teacher: {best['name']} -> py teacher_label.py{flags}")
    build_site()
    print("See py stats.py, tab Benchmarks")


if __name__ == "__main__":
    main()
