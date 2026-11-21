import json
import shutil
import time
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "data" / "model" / "settings"


def backup(file, kind, scores):
    FOLDER.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    if Path(file).exists():
        shutil.copy(file, FOLDER / f"{kind}_{stamp}{Path(file).suffix}")
    with open(FOLDER / "history.jsonl", "a") as d:
        d.write(json.dumps({"timestamp": stamp, "kind": kind, **scores}) + "\n")
