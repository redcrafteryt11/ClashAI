import json
from pathlib import Path
from crki.karten import alle

EINGABE = 0.15
EINSATZ = 1.0
FLUG = {"Arrows": 1.0, "Snowball": 0.8, "Fireball": 1.0, "Log": 0.6, "Zap": 0.1, "Graveyard": 0.4, "Rocket": 1.5, "Poison": 0.6}
GEMESSEN_DATEI = Path(__file__).resolve().parents[1] / "daten" / "modell" / "zeiten.json"
PROTOKOLL = Path(__file__).resolve().parents[1] / "daten" / "debug" / "zeiten.jsonl"
GEMESSEN = json.loads(GEMESSEN_DATEI.read_text()) if GEMESSEN_DATEI.exists() else {}
KOENIG = (9.0, 29.0)


def entfernung(x, y):
    return ((x - KOENIG[0]) ** 2 + (y - KOENIG[1]) ** 2) ** 0.5


def gruppe(meter):
    return "nah" if meter < 8 else "mittel" if meter < 16 else "weit"


def bis_wirkung(karte, x=None, y=None):
    k = alle().get(karte)
    if not (k and k.zauber):
        return EINGABE + EINSATZ
    if x is not None and f"{karte}_{gruppe(entfernung(x, y))}" in GEMESSEN:
        return EINGABE + GEMESSEN[f"{karte}_{gruppe(entfernung(x, y))}"]["median"]
    if karte in GEMESSEN:
        return EINGABE + GEMESSEN[karte]["median"]
    k = alle().get(karte)
    if k and k.zauber:
        return EINGABE + FLUG.get(karte, 0.8)
    return EINGABE + EINSATZ


def protokollieren(karte, sekunden, meter):
    PROTOKOLL.parent.mkdir(parents=True, exist_ok=True)
    with open(PROTOKOLL, "a") as d:
        d.write(json.dumps({"karte": karte, "sekunden": round(sekunden, 3), "entfernung": round(meter, 2)}) + "\n")
