import json
import random
import time
import sys
import shutil
from pathlib import Path
from ultralytics import YOLO
from crki.vision.classes_new import NAMES
from crki.model_names import model_name
from build_site import main as build_site
from crki.onnx_fix import directml_fallback

FOLDER = Path("data/dataset").resolve()
TARGET = Path("data/model")
TRAIN = Path("data/training").resolve()


def after_games(names):
    timestamp = sorted((n for n in names if n.isdigit()), key=int)
    rest = [n for n in names if not n.isdigit()]
    games, current = [], []
    for n in timestamp:
        if current and int(n) - int(current[-1]) > 60000:
            games.append(current)
            current = []
        current.append(n)
    if current:
        games.append(current)
    groups = games + [[n] for n in rest]
    random.Random(0).shuffle(groups)
    return [n for g in groups for n in g]


def split_games():
    names = (FOLDER / "checked.txt").read_text().split()
    test_names = {p.stem for p in Path("data/arena_test/images").glob("*.jpg")}
    names = sorted(set(n for n in names if (FOLDER / "images" / f"{n}.jpg").exists() and n not in test_names))
    names = after_games(names)
    test = max(1, len(names) // 10)
    extra = []
    for entry_list in ("katacr.txt", "auto.txt"):
        file = FOLDER / entry_list
        if file.exists():
            name_list = [n for n in file.read_text().split() if (FOLDER / "images" / f"{n}.jpg").exists()]
            extra += name_list
    synthetic_file = FOLDER / "synthetic.txt"
    if synthetic_file.exists():
        synthetic = [n for n in synthetic_file.read_text().split() if (FOLDER / "images" / f"{n}.jpg").exists()]
        random.Random(1).shuffle(synthetic)
        extra += synthetic[:(len(names) - test + len(extra)) // 9]
    arena = Path("data/arena_test").resolve()
    arena_names = sorted(set((arena / "checked.txt").read_text().split())) if (arena / "checked.txt").exists() else []
    verify = [str(FOLDER / "images" / f"{n}.jpg") for n in names[:test]] + [str(arena / "images" / f"{n}.jpg") for n in arena_names]
    (TRAIN / "val").write_text("\n".join(verify))
    (TRAIN / "train").write_text("\n".join(str(FOLDER / "images" / f"{n}.jpg") for n in names[test:] + extra))
    print(f"{len(names) - test} own training images, {len(extra)} synthetic and KataCR, {test} + {len(arena_names)} arena test images")


def arena_test():
    folder = Path("data/arena_test").resolve()
    checked = folder / "checked.txt"
    if not checked.exists():
        return
    names = sorted(set(checked.read_text().split()))
    (TRAIN / "arena_val").write_text("\n".join(str(folder / "images" / f"{n}.jpg") for n in names))
    yaml = TRAIN / "arena.yaml"
    yaml.write_text("train: " + str(TRAIN / "arena_val") + "\nval: " + str(TRAIN / "arena_val") + "\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMES)))
    green = [z for z in (TRAIN / "val").read_text().splitlines() if "arena_test" not in z] if (TRAIN / "val").exists() else []
    (TRAIN / "green_val").write_text("\n".join(green))
    green_yaml = TRAIN / "green.yaml"
    green_yaml.write_text("train: " + str(TRAIN / "green_val") + "\nval: " + str(TRAIN / "green_val") + "\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMES)))
    outcome = []
    for name, fpath in (("before", TRAIN / "before.pt"), ("best", TRAIN / "run" / "weights" / "best.pt"), ("last", TRAIN / "run" / "weights" / "last.pt")):
        if not fpath.exists():
            continue
        a = YOLO(str(fpath)).val(data=str(yaml), imgsz=640, device=0, verbose=False, plots=False).box
        g = YOLO(str(fpath)).val(data=str(green_yaml), imgsz=640, device=0, verbose=False, plots=False).box if green else None
        outcome.append((name, a, g))
    print("\nModel    | Green only   | Arena only")
    for name, a, g in outcome:
        green_text = f"{g.map50:.2f} / {g.map:.2f}" if g else "-"
        print(f"{name:<8} | {green_text:<12} | {a.map50:.2f} / {a.map:.2f}")
        print(f"ARENA-TEST {name}: mAP50 {a.map50:.3f}, mAP50-95 {a.map:.3f}")
    candidates = [(n, a, g) for n, a, g in outcome if n in ("best", "last")]
    pick = max(candidates, key=lambda c: c[1].map50, default=None)
    best = (pick[1], pick[2]) if pick else None
    if pick:
        print(f"Better in the arena: {pick[0]}" + (" -> run: py export_model.py last" if pick[0] == "last" else ""))
    file = Path("data/model/model_history.json")
    history = json.loads(file.read_text()) if file.exists() else []
    run = int((TRAIN / "run" / "weights" / "best.pt").stat().st_mtime) if (TRAIN / "run" / "weights" / "best.pt").exists() else 0
    if best:
        entry = {"date": time.strftime("%Y-%m-%d"), "arena50": round(best[0].map50, 3), "arena5095": round(best[0].map, 3), "green50": round(best[1].map50, 3) if best[1] else None, "green5095": round(best[1].map, 3) if best[1] else None, "val_set": "new", "weights": pick[0], "run": run}
        if history and history[-1].get("run") == run:
            history[-1].update(entry)
        else:
            history.append({"name": model_name(len(history)), **entry})
        file.write_text(json.dumps(history, indent=1))
        print("Saved to the model history, see py stats.py")
    build_site()


def main():
    TRAIN.mkdir(parents=True, exist_ok=True)
    if "--arena" in sys.argv:
        arena_test()
        return
    split_games()
    data = TRAIN / "data.yaml"
    data.write_text("train: " + str(TRAIN / "train") + "\nval: " + str(TRAIN / "val") + "\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMES)))
    test = "--test" in sys.argv
    new = "--new" in sys.argv
    prev = TRAIN / "run" / "weights" / "best.pt"
    start = Path("yolo11s.pt") if new or not prev.exists() else TRAIN / "before.pt"
    if start != Path("yolo11s.pt"):
        shutil.copy(prev, start)
        backup_file = TRAIN / "backups"
        backup_file.mkdir(exist_ok=True)
        shutil.copy(prev, backup_file / f"{time.strftime('%Y-%m-%d_%H-%M')}.pt")
        print("Continuing training of the previous model, that is much faster")
    model = YOLO(str(start))
    rounds = 20 if test else 150 if start == Path("yolo11s.pt") else 40
    model.train(data=str(data), imgsz=640, epochs=rounds, patience=20 if rounds == 150 else 5, batch=16, device=0, cache="disk", optimizer="AdamW", lr0=0.0005, project=str(TRAIN), name="run", exist_ok=True, fliplr=0.0, workers=8)
    if test:
        print("Test run done, model is NOT used by the bot")
        return
    arena_test()
    best_item = YOLO(str(TRAIN / "run" / "weights" / "best.pt"))
    onnx = best_item.export(format="onnx", imgsz=640, nms=True, half=False)
    TARGET.mkdir(parents=True, exist_ok=True)
    shutil.copy(onnx, TARGET / "units.onnx")
    directml_fallback()
    print("Done: data/model/units.onnx, bot.py uses it from now on")


if __name__ == "__main__":
    main()
