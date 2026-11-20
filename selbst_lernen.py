import ctypes
import random
import time
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from crki.arena import feld_zu_pixel, slot_pixel
from crki.datensatz import Y0, Y1
from crki.emulator.fenster import FensterBild
from crki.emulator.gpg import Emulator
from crki.emulator.maus import Maus
from crki.sehen.hand import HandErkennung, elixier
from crki.sehen.klassen_neu import NAMEN
from ultralytics import YOLO

ORDNER = Path("daten/datensatz")
MODELL = Path("daten/training/lauf/weights/best.pt")
LISTE = ORDNER / "automatisch.txt"
ZIEL = {"musketeer": 50, "skeleton": 40, "cannon": 25, "ice_golem": 25, "hog_rider": 20, "ice_spirit": 20}
F9, F10 = 0x78, 0x79
KARTEN = {
    "HogRider": ("hog_rider", 4, 1, 1.2, 2.1),
    "Musketeer": ("musketeer", 4, 1, 4.0, 3.0),
    "Cannon": ("cannon", 3, 1, 6.0, 2.3),
    "IceGolemite": ("ice_golem", 2, 1, 4.0, 2.3),
    "IceSpirits": ("ice_spirit", 1, 1, 1.0, 2.1),
    "Skeletons": ("skeleton", 1, 4, 2.5, 2.1),
}
ZAUBER = {"Log": 2, "Fireball": 4}
EIGENE = {k[0] for k in KARTEN.values()}
STRENG = EIGENE - {"musketeer"}
FLUSS = feld_zu_pixel(0, 16.5)[1] - Y0


def gedrueckt(code):
    return bool(ctypes.windll.user32.GetAsyncKeyState(code) & 1)


class Aufnahme:
    def __init__(self):
        self.emu = Emulator()
        self.emu.connect()
        self.quelle = FensterBild()
        self.maus = Maus()
        self.links, rechts = self.emu.spielbereich(self.emu.screenshot())
        self.f = (rechts - self.links) / 608
        self.hand = HandErkennung()
        self.anzahl = Counter()
        self.namen = LISTE.read_text().split() if LISTE.exists() else []
        for n in self.namen:
            for z in (ORDNER / "labels" / f"{n}.txt").read_text().splitlines():
                self.anzahl[NAMEN[int(z.split()[0])]] += 1
        self.modell = YOLO(str(MODELL))
        self.aufraeumen()

    def aufraeumen(self):
        behalten = []
        for n in self.namen:
            zeilen = (ORDNER / "labels" / f"{n}.txt").read_text().splitlines()
            klasse = NAMEN[int(zeilen[0].split()[0])]
            if klasse in STRENG:
                ergebnis = self.modell.predict(str(ORDNER / "images" / f"{n}.jpg"), conf=0.1, imgsz=640, device=0, verbose=False)[0]
                gesehen = {NAMEN[int(k)] for k in ergebnis.boxes.cls.tolist()}
                if klasse not in gesehen:
                    self.anzahl[klasse] -= len(zeilen)
                    continue
            behalten.append(n)
        if len(behalten) < len(self.namen):
            print(f"{len(self.namen) - len(behalten)} zweifelhafte Bilder aussortiert")
        self.namen = behalten
        LISTE.write_text("\n".join(self.namen))

    def bild(self):
        roh = None
        while roh is None:
            roh = self.quelle.screenshot()
        bild = cv2.resize(roh[:, self.links:self.links + round(608 * self.f)], (608, 1080))
        return bild

    def legen(self, slot, x, y):
        sx, sy = slot_pixel(slot)
        zx, zy = feld_zu_pixel(x, y)
        self.maus.karte_legen(self.links + round(sx * self.f), sy, self.links + round(zx * self.f), zy)

    def verfolgen(self, karte, x, y):
        klasse, _, menge, dauer, warten = KARTEN[karte]
        px, py = feld_zu_pixel(x, y)
        spuren = [(px, py - Y0 - 15)]
        start = time.time()
        while time.time() - start < warten:
            self.bild()
        gespeichert, flaechen = 0, []
        self.gruende = Counter()
        while time.time() - start < warten + dauer:
            bild = self.bild()[Y0:Y1]
            ergebnis = self.modell.predict(bild, conf=0.1, imgsz=640, device=0, agnostic_nms=True, verbose=False)[0]
            boxen = [(x0, y0, x1, y1, NAMEN[int(k)], c) for (x0, y0, x1, y1), k, c in zip(ergebnis.boxes.xyxy.tolist(), ergebnis.boxes.cls.tolist(), ergebnis.boxes.conf.tolist())]
            naehe = lambda b: min(np.hypot((b[0] + b[2]) / 2 - sx, (b[1] + b[3]) / 2 - sy) for sx, sy in spuren)
            treffer = sorted((b for b in boxen if naehe(b) < 70), key=naehe)[:menge]
            if not treffer:
                self.gruende["nichts gefunden"] += 1
                time.sleep(0.15)
                continue
            gegner = [b for b in boxen if b not in treffer and b[5] > 0.4 and b[4] not in EIGENE and (b[1] + b[3]) / 2 > FLUSS and naehe(b) < 160]
            if klasse in STRENG and any(b[4] != klasse for b in treffer):
                self.gruende["falsche Figur"] += 1
                continue
            if gegner or any(b[4] not in EIGENE and b[5] > 0.6 for b in treffer):
                self.gruende["Gegner in der Nähe"] += 1
                continue
            flaeche = sum((b[2] - b[0]) * (b[3] - b[1]) for b in treffer) / len(treffer)
            if len(flaechen) >= 2 and flaeche > 2.5 * np.median(flaechen):
                self.gruende["Kasten zu groß"] += 1
                continue
            flaechen.append(flaeche)
            spuren = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in treffer]
            for b in treffer:
                self.gruende["Modell sah " + b[4]] += 1
            self.speichern(bild, klasse, treffer)
            gespeichert += 1
            time.sleep(0.3)
        return gespeichert

    def speichern(self, bild, klasse, treffer):
        name = f"auto_{int(time.time() * 1000)}"
        h, w = bild.shape[:2]
        k = NAMEN.index(klasse)
        zeilen = [f"{k} {(x0 + x1) / 2 / w:.5f} {(y0 + y1) / 2 / h:.5f} {(x1 - x0) / w:.5f} {(y1 - y0) / h:.5f}" for x0, y0, x1, y1, *_ in treffer]
        self.anzahl[klasse] += len(treffer)
        cv2.imwrite(str(ORDNER / "images" / f"{name}.jpg"), bild, [cv2.IMWRITE_JPEG_QUALITY, 95])
        (ORDNER / "labels" / f"{name}.txt").write_text("\n".join(zeilen))
        self.namen.append(name)
        LISTE.write_text("\n".join(self.namen))

    def runde(self):
        bild = self.bild()
        karten = self.hand.hand(bild)
        elix = elixier(bild)
        offen = [(i, k[0]) for i, k in enumerate(karten) if k[0] in KARTEN and self.anzahl[KARTEN[k[0]][0]] < ZIEL[KARTEN[k[0]][0]]]
        offen = [(i, n) for i, n in offen if KARTEN[n][1] <= elix]
        if offen:
            slot, karte = min(offen, key=lambda t: self.anzahl[KARTEN[t[1]][0]])
            if karte == "Cannon":
                x, y = random.uniform(4, 14), random.uniform(19, 21)
            else:
                x, y = random.choice([random.uniform(6.2, 7.2), random.uniform(10.8, 11.8)]), random.uniform(24, 25.5)
            self.legen(slot, x, y)
            n = self.verfolgen(karte, x, y)
            print(f"{karte}: {n} Bilder ({', '.join(f'{k} {v}' for k, v in self.gruende.items()) or 'alles ok'}), Stand: " + ", ".join(f"{KARTEN[k][0]} {self.anzahl[KARTEN[k][0]]}/{ZIEL[KARTEN[k][0]]}" for k in KARTEN))
            return
        if elix < 9:
            return
        for slot, k in enumerate(karten):
            if k[0] in ZAUBER:
                self.legen(slot, random.uniform(3, 15), 6)
            elif k[0] in KARTEN:
                self.legen(slot, random.choice([1, 17]), 30)
            else:
                continue
            time.sleep(1.5)
            return

    def start(self):
        print("Starte ein Trainingslager-Spiel mit deinem Hog-2.6-Deck.")
        print("F9 = Aufnahme an/aus, F10 = beenden. Ich lege selbst Karten und beschrifte sie.")
        aktiv = False
        while not gedrueckt(F10):
            if gedrueckt(F9):
                aktiv = not aktiv
                print("Aufnahme", "AN" if aktiv else "AUS")
            bild = self.bild()
            if aktiv and sum(k[0] is not None for k in self.hand.hand(bild)) >= 2:
                self.runde()
            if all(self.anzahl[k[0]] >= ZIEL[k[0]] for k in KARTEN.values()):
                print("Fertig, alle Karten haben genug Bilder")
                break
            time.sleep(0.05)
        print(f"{len(self.namen)} automatisch beschriftete Bilder in {LISTE}")


if __name__ == "__main__":
    Aufnahme().start()
