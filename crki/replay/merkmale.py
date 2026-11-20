import json
from pathlib import Path
import numpy as np

HOG_26 = ("hog-rider", "musketeer", "cannon", "ice-golem", "ice-spirit", "skeletons", "the-log", "fireball")
KOSTEN = {"hog-rider": 4, "musketeer": 4, "cannon": 3, "ice-golem": 2, "ice-spirit": 1, "skeletons": 1, "the-log": 2, "fireball": 4}
VERLAUF = 16
BREITE, HOEHE = 18, 32
FELDER = BREITE * HOEHE
VOKABEL = Path(__file__).resolve().parents[2] / "daten" / "modell" / "vokabel.json"
ALLGEMEINE = 14


def basis(k):
    return k.removesuffix("-ev1").removesuffix("-hero")


def regen(t):
    return 1 / 2.8 if t < 120 else 2 / 2.8 if t < 240 else 3 / 2.8


def elixier_bis(zuege, seite, t, kosten):
    e, zeit = 5.0, 0.0
    for z in zuege:
        if z["zeit"] >= t:
            break
        e = min(10.0, e + (z["zeit"] - zeit) * regen(zeit))
        zeit = z["zeit"]
        if z["seite"] == seite:
            e = max(0.0, e - kosten.get(z["karte"], 3))
    return min(10.0, e + (t - zeit) * regen(zeit))


def in_hand(zuege, t):
    eigene = [z["karte"] for z in zuege if z["seite"] == 0 and z["zeit"] < t]
    gesperrt = set(eigene[-4:])
    return [0.0 if k in gesperrt else 1.0 for k in HOG_26]


def merkmale(zuege, t, vokabel, kosten_gegner, hand=None, elix_eigen=None, elix_gegner=None):
    vorher = [z for z in zuege if z["zeit"] < t][-VERLAUF:]
    ereignisse = np.zeros((VERLAUF, 6), np.float32)
    karten = np.zeros(VERLAUF, np.int64)
    for i, z in enumerate(vorher):
        karten[i] = vokabel.get(z["karte"], 1)
        ereignisse[i] = (1, z["seite"], z["x"] / BREITE, z["y"] / HOEHE, min(t - z["zeit"], 20) / 20, (t - z["zeit"]) < 2)
    alle_kosten = {**KOSTEN, **kosten_gegner}
    e0 = elixier_bis(zuege, 0, t, alle_kosten) if elix_eigen is None else elix_eigen
    e1 = elixier_bis(zuege, 1, t, alle_kosten) if elix_gegner is None else elix_gegner
    h = in_hand(zuege, t) if hand is None else hand
    allgemein = np.array([t / 300, t >= 120, t >= 240, e0 / 10, e1 / 10, len(vorher) / VERLAUF, *h], np.float32)
    return karten, ereignisse, allgemein


def vokabel_laden():
    return json.loads(VOKABEL.read_text())
