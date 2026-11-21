import json
import time
import uuid
from pathlib import Path
import cv2
import numpy as np
from crki.deck import datei

ENDE_BILDER = Path("daten/debug/ende")


def ergebnis(bild):
    r, g, b = (bild[:, :, i].astype(int) for i in (2, 1, 0))
    rot = np.where(((r > 140) & (g < 70) & (b < 120)).mean(1) > 0.5)[0]
    blau = np.where(((b > 150) & (r < 100) & (g > 60)).mean(1) > 0.5)[0]
    if not len(rot) or not len(blau) or rot[0] >= blau[0]:
        return None
    gold = (r > 200) & (g > 150) & (b < 100)
    gegner = int(gold[max(rot[0] - 110, 0):rot[0]].sum())
    wir = int(gold[max(blau[0] - 110, 0):blau[0]].sum())
    if gegner > 1.5 * wir and gegner > 800:
        return False
    if wir > 1.5 * gegner and wir > 800:
        return True
    return None


def speichern(zuege, sieg, bild):
    if sum(z["seite"] == 0 for z in zuege) < 3:
        return False
    ENDE_BILDER.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(ENDE_BILDER / f"{int(time.time())}_{sieg}.jpg"), bild)
    ziel = datei("bot")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with open(ziel, "a") as d:
        d.write(json.dumps({"tag": uuid.uuid4().hex, "zeit": time.time(), "seite": "team", "sieg": sieg, "normalisiert": True, "zuege": zuege}) + "\n")
    return True
