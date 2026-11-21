import io
import json
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path
import cv2
from crki.vision.classes_new import NAMES

PROJECTS = (
    "test-rhlsu/clash-dataset",
    "clash-olbwx/clash-d9pdh",
    "nathan-yan/clash-royale-detection-cysig",
    "angelfire/clash-royale-cylln",
)
RAW = Path("data/roboflow")
TARGET = Path("data/dataset")
EXTRA = {"mini_p": "minipekka", "mini_pekka": "minipekka", "log": "the_log", "royale_giant": "royal_giant", "x-bow": "x_bow", "xbow": "x_bow", "zappies": "zappy", "goblin_barrel": "goblin_barrel", "skeleton_army": "skeleton", "royal_hogs": "royal_hog", "wall_breakers": "wall_breaker", "rascals": "rascal_boy", "minion_horde": "minion", "three_musketeers": "musketeer", "baby_dragon": "baby_dragon", "elixir_golem": "elixir_golem_large", "phoenix": "phoenix_large", "mega_minion": "mega_minion", "bomb": None}


def query(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read())


COMPACT = {n.replace("_", ""): n for n in NAMES}
COMPACT.update({"arrow": "arrows", "log": "the_log", "minip": "minipekka", "royalegiant": "royal_giant", "elixirpump": "elixir_collector", "golemmini": "golemite", "elixirgolem": "elixir_golem_large", "goldenknight": "golden_knight", "rascalboy": "rascal_boy", "rascalgirl": "rascal_girl", "zappies": "zappy", "canon": "cannon", "minionhorde": "minion", "goblinbarrel": "goblin_barrel", "royalhogs": "royal_hog", "wallbreakers": "wall_breaker", "skeletons": "skeleton", "tornado": "tornado", "freeze": "freeze", "giantbomb": None, "cursedhog": None, "hungrydragon": None, "teslahidden": "tesla"})


def assign(name):
    n = name.lower().strip().replace("-", "_").replace(" ", "_")
    if n.startswith(("card", "inh", "ac", "t_", "c_")):
        return None
    for prefix in ("ally_", "enemy_", "a_", "en"):
        if n.startswith(prefix):
            n = n[len(prefix):]
            break
    n = n.removesuffix("_evo").replace("_", "")
    if n in COMPACT:
        return COMPACT[n]
    for candidate in (n.removesuffix("s"), n.removesuffix("es")):
        if candidate in COMPACT:
            return COMPACT[candidate]
    return None


def load_one(keyname, proj):
    ws, pr = proj.split("/")
    info = query(f"https://api.roboflow.com/{ws}/{pr}?api_key={keyname}")
    version = max(int(v["id"].split("/")[-1]) for v in info["versions"])
    export = query(f"https://api.roboflow.com/{ws}/{pr}/{version}/yolov8?api_key={keyname}")["export"]["link"]
    folder = RAW / pr
    if (folder / "data.yaml").exists():
        return folder
    with urllib.request.urlopen(export, timeout=600) as r:
        zipfile.ZipFile(io.BytesIO(r.read())).extractall(folder)
    return folder


def adopt(folder, abbrev):
    import yaml
    names = yaml.safe_load((folder / "data.yaml").read_text())["names"]
    names = list(names.values()) if isinstance(names, dict) else names
    table = {i: assign(n) for i, n in enumerate(names)}
    print("  Classes:", ", ".join(f"{n}->{table[i] or 'X'}" for i, n in enumerate(names)))
    new = 0
    with open(TARGET / "checked.txt", "a") as entry_list:
        for image in folder.glob("*/images/*"):
            label = image.parent.parent / "labels" / (image.stem + ".txt")
            if not label.exists():
                continue
            text_lines = []
            for z in label.read_text().splitlines():
                t = z.split()
                if len(t) == 5 and table.get(int(t[0])):
                    text_lines.append(" ".join([str(NAMES.index(table[int(t[0])])), *t[1:]]))
            if not text_lines:
                continue
            name = f"rf_{abbrev}_{new}"
            img = cv2.imread(str(image))
            if img is None:
                continue
            cv2.imwrite(str(TARGET / "images" / f"{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            (TARGET / "labels" / f"{name}.txt").write_text("\n".join(text_lines))
            entry_list.write(name + "\n")
            new += 1
    print(f"  {new} images adopted")


def cleanup():
    for p in list((TARGET / "images").glob("rf_*")) + list((TARGET / "labels").glob("rf_*")):
        p.unlink()
    entry_list = TARGET / "checked.txt"
    entry_list.write_text("".join(z + "\n" for z in entry_list.read_text().split() if not z.startswith("rf_")))


def main():
    if len(sys.argv) < 2:
        print("Usage: python load_roboflow.py YOUR_API_KEY")
        return
    cleanup()
    for i, proj in enumerate(PROJECTS):
        print(proj)
        try:
            adopt(load_one(sys.argv[1], proj), i)
        except Exception as error:
            print("  skipped:", error)


if __name__ == "__main__":
    main()
