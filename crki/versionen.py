import json
import shutil
import time
from pathlib import Path

ORDNER = Path(__file__).resolve().parents[1] / "daten" / "modell" / "einstellungen"


def sichern(datei, art, werte):
    ORDNER.mkdir(parents=True, exist_ok=True)
    stempel = time.strftime("%Y%m%d_%H%M%S")
    if Path(datei).exists():
        shutil.copy(datei, ORDNER / f"{art}_{stempel}{Path(datei).suffix}")
    with open(ORDNER / "verlauf.jsonl", "a") as d:
        d.write(json.dumps({"zeit": stempel, "art": art, **werte}) + "\n")
