import difflib
import os
import sys
import time
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from crki.sehen.klassen_neu import NAMEN

ORDNER = Path("daten/arenatest" if "--arena" in sys.argv else "daten/datensatz")
GEPRUEFT = ORDNER / "geprueft.txt"
FENSTER = "Korrigieren"
SPIEL_LUECKE = 60000
UEBERNEHMEN = 4500
ABSTAND = 2000
SICHER = 0.75
STICHPROBE = 10
DURCHGEWUNKEN = ORDNER / "durchgewunken.txt"
SUCHEN = 70
MIN_TREFFER = 0.45
MIN_VORSCHLAG = 0.25
GRIFF = 7
LEISTE = 220


def laden(name):
    pfad = ORDNER / "labels" / f"{name}.txt"
    if not pfad.exists():
        return []
    return [[int(t[0]), *map(float, t[1:])] for t in (z.split() for z in pfad.read_text().splitlines()) if t]


def speichern(name, boxen):
    (ORDNER / "labels" / f"{name}.txt").write_text("\n".join(f"{k} {x:.5f} {y:.5f} {w:.5f} {h:.5f}" for k, x, y, w, h in boxen))
    with open(GEPRUEFT, "a") as d:
        d.write(name + "\n")


DEUTSCH = {
    "walkuere": "valkyrie", "walküre": "valkyrie", "walkyrie": "valkyrie", "hexe": "witch", "nachthexe": "night_witch",
    "magier": "wizard", "eismagier": "ice_wizard", "elektromagier": "electro_wizard", "prinz": "prince", "prinzessin": "princess",
    "ritter": "knight", "riese": "giant", "minipekka": "minipekka", "mini_pekka": "minipekka", "pekka": "pekka",
    "widderreiterin": "ram_rider", "schweinereiter": "hog_rider", "musketierin": "musketeer", "kanone": "cannon",
    "eisgolem": "ice_golem", "eisgeist": "ice_spirit", "skelett": "skeleton", "skelette": "skeleton", "baumstamm": "the_log",
    "feuerball": "fireball", "babydrache": "baby_dragon", "infernodrache": "inferno_dragon", "elektrodrache": "electro_dragon",
    "magischer_bogenschuetze": "magic_archer", "bogenschuetze": "archer", "bogenschützin": "archer", "pfeile": "arrows",
    "pfeilgoblin": "dart_goblin", "speergoblin": "spear_goblin", "goblins": "goblin", "lakai": "minion", "lakaien": "minion",
    "heilerin": "battle_healer", "healer": "battle_healer", "royal_guard": "royal_guardian", "royale_guard": "royal_guardian",
    "rekrut": "royal_recruit", "barbar": "barbarian", "barbaren": "barbarian", "fledermaus": "bat", "holzfaeller": "lumberjack",
    "henker": "executioner", "bowler": "bowler", "drachen": "baby_dragon", "golem": "golem", "elixiergolem": "elixir_golem_large",
}


from crki.deck import DECK


def schnellklassen():
    return [NAMEN.index(n) for n in DECK["klassen"] if n in NAMEN][:10]


def suchen(text):
    text = text.strip().lower().replace(" ", "_").replace("-", "_")
    if not text:
        return []
    ziel = DEUTSCH.get(text, text)
    exakt = [i for i, n in enumerate(NAMEN) if n == ziel]
    anfang = [i for i, n in enumerate(NAMEN) if n.startswith(text)]
    deutsch = [NAMEN.index(v) for k, v in DEUTSCH.items() if k.startswith(text) and v in NAMEN]
    teil = [i for i, n in enumerate(NAMEN) if text in n]
    aehnlich = [NAMEN.index(n) for n in difflib.get_close_matches(ziel, NAMEN, n=5, cutoff=0.5)]
    return list(dict.fromkeys(exakt + anfang + deutsch + teil + aehnlich))[:9]


def iou(a, c):
    ax0, ay0, ax1, ay1 = a[1] - a[3] / 2, a[2] - a[4] / 2, a[1] + a[3] / 2, a[2] + a[4] / 2
    cx0, cy0, cx1, cy1 = c[1] - c[3] / 2, c[2] - c[4] / 2, c[1] + c[3] / 2, c[2] + c[4] / 2
    schnitt = max(0, min(ax1, cx1) - max(ax0, cx0)) * max(0, min(ay1, cy1) - max(ay0, cy0))
    return schnitt / max(a[3] * a[4] + c[3] * c[4] - schnitt, 1e-9)


class Vorschlag:
    def __init__(self):
        self.e = None
        try:
            from crki.sehen.einheiten import EinheitenErkennung
            e = EinheitenErkennung()
            self.e = e if e.eigenes else None
        except Exception as fehler:
            print("Keine neuen Vorschläge, nutze gespeicherte Boxen:", fehler)

    def boxen(self, bild):
        if not self.e:
            return None
        x, f, links, oben = self.e._vorbereiten(cv2.cvtColor(bild, cv2.COLOR_BGR2RGB))
        pred = self.e.netz.run([self.e.aus], {self.e.ein: x})[0][0]
        h, b = bild.shape[:2]
        aus = []
        for l, o, r, u, s, k in pred[pred[:, 4] > MIN_VORSCHLAG]:
            x0, y0, x1, y1 = (l - links) / f, (o - oben) / f, (r - links) / f, (u - oben) / f
            aus.append([int(k), (x0 + x1) / 2 / b, (y0 + y1) / 2 / h, (x1 - x0) / b, (y1 - y0) / h, float(s)])
        return aus


def verfolgen(box, alt_bild, bild):
    h, b = bild.shape[:2]
    _, x, y, w, hh = box[:5]
    x0, y0, x1, y1 = int((x - w / 2) * b), int((y - hh / 2) * h), int((x + w / 2) * b), int((y + hh / 2) * h)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, b), min(y1, h)
    if x1 - x0 < 6 or y1 - y0 < 6:
        return None
    vorlage = alt_bild[y0:y1, x0:x1]
    sx0, sy0 = max(x0 - SUCHEN, 0), max(y0 - SUCHEN, 0)
    bereich = bild[sy0:min(y1 + SUCHEN, h), sx0:min(x1 + SUCHEN, b)]
    if bereich.shape[0] < vorlage.shape[0] or bereich.shape[1] < vorlage.shape[1]:
        return None
    _, wert, _, (dx, dy) = cv2.minMaxLoc(cv2.matchTemplate(bereich, vorlage, cv2.TM_CCOEFF_NORMED))
    if wert < MIN_TREFFER:
        return None
    nx0, ny0 = sx0 + dx, sy0 + dy
    return [box[0], (nx0 + (x1 - x0) / 2) / b, (ny0 + (y1 - y0) / 2) / h, w, hh, -1.0]


def vorbereiten(name, vorschlag, bild, vorher, alt_bild):
    gespeichert = [[*box, 0.5] for box in laden(name)]
    neu = vorschlag.boxen(bild)
    if neu is None:
        neu = gespeichert
    else:
        neu += [g for g in gespeichert if not any(iou(g, m) > 0.3 for m in neu)]
    if not vorher:
        return neu
    vorher = [v for p in vorher if (v := verfolgen(p, alt_bild, bild))]
    if not vorher:
        return neu
    for m in neu:
        p = max(vorher, key=lambda p: iou(m, p))
        if iou(m, p) > 0.5:
            m[0], m[5] = p[0], 1.0
    for p in vorher:
        if not any(m[0] == p[0] and iou(m, p) > 0.3 for m in neu):
            neu.append([*p[:5], -1.0])
    return neu


def sicher(boxen, vorher):
    if vorher is None or any(box[5] < SICHER for box in boxen):
        return False
    return bool(boxen) or not vorher


def farbe(conf):
    if conf < 0:
        return (255, 170, 0)
    if conf >= 0.7:
        return (0, 220, 0)
    return (0, 220, 255) if conf >= 0.4 else (0, 0, 255)


def ecken(box, b, h):
    _, x, y, w, hh = box[:5]
    return (x - w / 2) * b, (y - hh / 2) * h, (x + w / 2) * b, (y + hh / 2) * h


def main():
    schnell = schnellklassen()
    fertig = set(GEPRUEFT.read_text().split()) if GEPRUEFT.exists() else set()
    letzte = int(sys.argv[sys.argv.index("--letzte") + 1]) if "--letzte" in sys.argv else 0
    if letzte:
        reihe = list(dict.fromkeys(GEPRUEFT.read_text().split()))[-letzte:]
        fertig -= set(reihe)
    if letzte:
        offen = [n for n in reihe if (ORDNER / "images" / f"{n}.jpg").exists()]
    elif "--eigene" in sys.argv:
        offen = [n for n in (ORDNER / "eigene_offen.txt").read_text().split() if n not in fertig]
    else:
        offen = sorted(p.stem for p in (ORDNER / "images").glob("*.jpg") if p.stem not in fertig and not p.stem.startswith(("syn_", "kcr_", "auto_")))
    if "--arena" not in sys.argv and not letzte:
        test = Path("daten/arenatest/images")
        offen = [n for n in offen if not (test / f"{n}.jpg").exists()]
    von, bis = DECK["zeitraum"]
    vorher = len(offen)
    offen = [n for n in offen if letzte or not n.isdigit() or von <= int(n) < bis]
    if vorher != len(offen):
        print(f"Nur Bilder aus Spielen mit diesem Deck: {vorher} -> {len(offen)} (anderes Deck: $env:CRKI_DECK=\"hog26\")")
    offen = sorted(offen, key=lambda n: int(n) if n.isdigit() else 0)
    if "--alle" not in sys.argv and not letzte:
        duenn, zuletzt = [n for n in offen if not n.isdigit()], None
        offen_set = set(offen)
        zeiten = sorted({int(n) for n in offen if n.isdigit()} | {int(n) for n in fertig if n.isdigit()})
        for t in zeiten:
            if str(t) not in offen_set:
                zuletzt = t
            elif zuletzt is None or t - zuletzt >= ABSTAND:
                duenn.append(str(t))
                zuletzt = t
        print(f"Ausgedünnt: jedes Bild mindestens {ABSTAND / 1000:.0f} s auseinander, {len(offen)} -> {len(duenn)}")
        offen = duenn
    print(f"{len(offen)} Bilder offen, {len(fertig)} schon geprüft")
    print("Box ziehen = neu (in einer Box: Strg halten), Box ziehen = verschieben, Ecke ziehen = Größe")
    print("1-0 = Deck-Klasse, T = Suche im Fenster (leer: Gegner dieses Spiels), Rechtsklick = löschen")
    print("Leertaste = ok, X = wegwerfen, Z = rückgängig, B = Boxen vom Bild davor an/aus, Q = beenden")
    print("Mit --durchwinken gehen sichere Bilder automatisch durch")
    vorschlag = Vorschlag()
    cv2.namedWindow(FENSTER)
    z = {"maus": (0, 0), "modus": None, "neu": None, "suche": None, "uebernehmen": "--ohne-vorher" not in sys.argv}
    letzte, vorher, vorher_name, vorher_bild, spiel = None, None, None, None, Counter()
    start, geschafft, gewunken = time.time(), 0, 0
    durchwinken = "--durchwinken" in sys.argv
    if durchwinken:
        print(f"Durchwink-Modus: sichere Bilder gehen automatisch durch, jedes {STICHPROBE}. wird dir zur Kontrolle gezeigt")

    for nr, name in enumerate(offen):
        bild = cv2.imread(str(ORDNER / "images" / f"{name}.jpg"))
        if bild is None:
            print(f"{name}.jpg fehlt, übersprungen")
            continue
        h, b = bild.shape[:2]
        nah = vorher_name and name.isdigit() and vorher_name.isdigit()
        if not (nah and int(name) - int(vorher_name) < SPIEL_LUECKE):
            spiel = Counter()
        if letzte:
            boxen = [[*box, 1.0] for box in laden(name)]
        else:
            boxen = vorbereiten(name, vorschlag, bild, vorher if z["uebernehmen"] and nah and int(name) - int(vorher_name) < UEBERNEHMEN else None, vorher_bild)
        if durchwinken and not letzte and sicher(boxen, vorher if nah and int(name) - int(vorher_name) < UEBERNEHMEN else None):
            gewunken += 1
            if gewunken % STICHPROBE:
                speichern(name, [box[:5] for box in boxen])
                with open(DURCHGEWUNKEN, "a") as d:
                    d.write(name + "\n")
                fertig.add(name)
                spiel.update(box[0] for box in boxen)
                vorher, vorher_name, vorher_bild = [list(box) for box in boxen], name, bild
                continue
            print(f"Stichprobe: {name} wäre durchgewunken worden, bitte prüfen")
        verlauf = []
        z.update(modus=None, neu=None, suche=None)

        def unter(px, py):
            treffer = [i for i, box in enumerate(boxen) if ecken(box, b, h)[0] <= px <= ecken(box, b, h)[2] and ecken(box, b, h)[1] <= py <= ecken(box, b, h)[3]]
            return min(treffer, key=lambda i: boxen[i][3] * boxen[i][4], default=None)

        def maus(ereignis, px, py, flags, _):
            z["maus"] = (px, py)
            if ereignis == cv2.EVENT_LBUTTONDOWN and px < b:
                z["start"] = (px, py)
                if not flags & cv2.EVENT_FLAG_CTRLKEY:
                    for i, box in enumerate(boxen):
                        x0, y0, x1, y1 = ecken(box, b, h)
                        for ex, ey, fx, fy in ((x0, y0, x1, y1), (x1, y0, x0, y1), (x0, y1, x1, y0), (x1, y1, x0, y0)):
                            if abs(px - ex) <= GRIFF and abs(py - ey) <= GRIFF:
                                verlauf.append([list(x) for x in boxen])
                                z.update(modus="groesse", idx=i, fest=(fx, fy))
                                return
                    i = unter(px, py)
                    if i is not None:
                        verlauf.append([list(x) for x in boxen])
                        z.update(modus="schieben", idx=i, alt=list(boxen[i]))
                        return
                z["modus"] = "neu"
            elif ereignis == cv2.EVENT_MOUSEMOVE and z["modus"] in ("schieben", "groesse"):
                box = boxen[z["idx"]]
                if z["modus"] == "schieben":
                    box[1] = z["alt"][1] + (px - z["start"][0]) / b
                    box[2] = z["alt"][2] + (py - z["start"][1]) / h
                else:
                    fx, fy = z["fest"]
                    box[1:5] = [(fx + px) / 2 / b, (fy + py) / 2 / h, max(abs(px - fx), 2) / b, max(abs(py - fy), 2) / h]
                box[5] = 1.0
            elif ereignis == cv2.EVENT_LBUTTONUP:
                if z["modus"] == "neu":
                    x0, y0 = z["start"]
                    if abs(px - x0) > 4 and abs(py - y0) > 4:
                        z["neu"] = ((x0 + px) / 2 / b, (y0 + py) / 2 / h, abs(px - x0) / b, abs(py - y0) / h)
                z["modus"] = None
            elif ereignis == cv2.EVENT_RBUTTONDOWN:
                i = unter(px, py)
                if i is not None:
                    verlauf.append([list(x) for x in boxen])
                    boxen.pop(i)

        cv2.setMouseCallback(FENSTER, maus)

        def setzen(k):
            nonlocal letzte
            letzte = k
            verlauf.append([list(x) for x in boxen])
            if z["neu"]:
                boxen.append([k, *z["neu"], 1.0])
                z["neu"] = None
            elif (i := unter(*z["maus"])) is not None:
                boxen[i][0], boxen[i][5] = k, 1.0
            z["suche"] = None

        while True:
            if z["suche"] is None:
                liste = []
            elif z["suche"]:
                liste = suchen(z["suche"])
            else:
                liste = [k for k, _ in spiel.most_common() if k not in schnell][:9]
            anzeige = bild.copy()
            for box in boxen:
                x0, y0, x1, y1 = map(int, ecken(box, b, h))
                c = farbe(box[5])
                cv2.rectangle(anzeige, (x0, y0), (x1, y1), c, 1)
                text = NAMEN[box[0]] + (f" {box[5]:.2f}" if 0 < box[5] < 1 else "")
                cv2.putText(anzeige, text, (x0, y0 - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.4, c, 1)
            if z["modus"] == "neu":
                cv2.rectangle(anzeige, z["start"], z["maus"], (255, 255, 255), 1)
            if z["neu"]:
                cv2.putText(anzeige, "Klasse? 1-0 oder T", (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            leiste = np.zeros((h, LEISTE, 3), np.uint8)
            minuten = max((time.time() - start) / 60, 0.1)
            for j, (t, c) in enumerate(((f"Bild {nr + 1} / {len(offen)}", (255, 255, 255)), (f"{geschafft / minuten:.1f} Bilder/min", (200, 200, 200)))):
                cv2.putText(leiste, t, (8, 20 + j * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 1)
            for i, k in enumerate(schnell):
                cv2.putText(leiste, f"{(i + 1) % 10}: {NAMEN[k]}", (8, 72 + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
            if z["suche"] is not None:
                titel = f"Suche: {z['suche']}_" if z["suche"] else "Gegner dieses Spiels:"
                cv2.putText(leiste, titel, (8, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1)
                for i, k in enumerate(liste):
                    cv2.putText(leiste, f"{i + 1}: {NAMEN[k]}", (8, 314 + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 220, 255), 1)
                cv2.putText(leiste, "Enter = erster, Esc = zu", (8, 314 + 9 * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)
            for j, (t, c) in enumerate((("sicher", farbe(0.9)), ("unsicher", farbe(0.5)), ("sehr unsicher", farbe(0.2)), ("vom Bild davor", farbe(-1)))):
                cv2.putText(leiste, t, (8, h - 90 + j * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1)
            cv2.imshow(FENSTER, np.hstack([anzeige, leiste]))
            taste = cv2.waitKey(15) & 0xFF
            if taste == 255:
                continue
            if z["suche"] is not None:
                if taste == 27:
                    z["suche"] = None
                elif taste == 8:
                    z["suche"] = z["suche"][:-1]
                elif taste == 13 and liste:
                    setzen(liste[0])
                elif ord("1") <= taste <= ord("9") and taste - ord("1") < len(liste):
                    setzen(liste[taste - ord("1")])
                elif chr(taste).isalpha() or chr(taste) in "_ ":
                    z["suche"] += chr(taste).lower()
                continue
            if ord("0") <= taste <= ord("9"):
                nummer = (taste - ord("1")) % 10
                if nummer < len(schnell):
                    setzen(schnell[nummer])
            elif taste in (ord("t"), 9):
                z["suche"] = ""
            elif taste == ord("b"):
                z["uebernehmen"] = not z["uebernehmen"]
                if not z["uebernehmen"]:
                    verlauf.append([list(x) for x in boxen])
                    boxen[:] = [b for b in boxen if b[5] >= 0]
                print("Boxen vom Bild davor:", "an" if z["uebernehmen"] else "aus")
            elif taste == ord("z") and verlauf:
                boxen[:] = verlauf.pop()
            elif taste == ord(" ") and not z["neu"]:
                speichern(name, [box[:5] for box in boxen])
                fertig.add(name)
                spiel.update(box[0] for box in boxen)
                vorher, vorher_name, vorher_bild = [list(box) for box in boxen], name, bild
                geschafft += 1
                break
            elif taste == ord("x"):
                os.remove(ORDNER / "images" / f"{name}.jpg")
                (ORDNER / "labels" / f"{name}.txt").unlink(missing_ok=True)
                break
            elif taste == ord("q"):
                break
        if taste == ord("q"):
            break
    print(f"Diese Runde: {geschafft} Bilder selbst, {gewunken - gewunken // STICHPROBE} durchgewunken, in {(time.time() - start) / 60:.0f} min, insgesamt {len(fertig)} geprüft")


if __name__ == "__main__":
    main()
