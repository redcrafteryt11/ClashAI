import json
from pathlib import Path
from crki.cards import all_cards

INPUT = 0.15
DEPLOY = 1.0
FLIGHT = {"Arrows": 1.0, "Snowball": 0.8, "Fireball": 1.0, "Log": 0.6, "Zap": 0.1, "Graveyard": 0.4, "Rocket": 1.5, "Poison": 0.6}
MEASURED_FILE = Path(__file__).resolve().parents[1] / "data" / "model" / "timings.json"
LOG = Path(__file__).resolve().parents[1] / "data" / "debug" / "timings.jsonl"
MEASURED = json.loads(MEASURED_FILE.read_text()) if MEASURED_FILE.exists() else {}
KING = (9.0, 29.0)


def dist(x, y):
    return ((x - KING[0]) ** 2 + (y - KING[1]) ** 2) ** 0.5


def group(meter):
    return "near" if meter < 8 else "mid" if meter < 16 else "far"


def time_to_effect(card, x=None, y=None):
    k = all_cards().get(card)
    if not (k and k.spell):
        return INPUT + DEPLOY
    if x is not None and f"{card}_{group(dist(x, y))}" in MEASURED:
        return INPUT + MEASURED[f"{card}_{group(dist(x, y))}"]["median"]
    if card in MEASURED:
        return INPUT + MEASURED[card]["median"]
    k = all_cards().get(card)
    if k and k.spell:
        return INPUT + FLIGHT.get(card, 0.8)
    return INPUT + DEPLOY


def log_timing(card, seconds, meter):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as d:
        d.write(json.dumps({"card": card, "seconds": round(seconds, 3), "dist": round(meter, 2)}) + "\n")
