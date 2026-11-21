import re
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from crki.sehen.kartennamen import zu_karte
from crki.sehen.layout import ELIXIER_PRO, ELIXIER_X0, ELIXIER_Y, SLOTS, SUCH_RAND, SUCH_Y, VORLAGE_RAND, VORLAGE_Y

DATEN = Path(__file__).resolve().parents[2] / "daten"
ORDNER = DATEN / "kartenbilder"
EIGENE = DATEN / "karten_eigen"
UNBEKANNT = DATEN / "karten_unbekannt"
BLOECKE = 4
SCHWELLE = 0.6
AUSSCHNITT = (0.14, 0.86, 0.12, 0.60)
SKALA = 0.76


def _grau(x):
    return cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)


def _suchbereich(bild, slot):
    x0, x1 = SLOTS[slot]
    return _grau(bild[SUCH_Y[0]:SUCH_Y[1], x0 + SUCH_RAND:x1 - SUCH_RAND])


def _aus_icon(pfad):
    im = cv2.imread(str(pfad), cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 4:
        a = im[:, :, 3:] / 255.0
        im = (im[:, :, :3] * a + 30 * (1 - a)).astype(np.uint8)
    h, w = im.shape[:2]
    x0, x1, y0, y1 = AUSSCHNITT
    return cv2.resize(_grau(im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]), None, fx=SKALA, fy=SKALA)


def _vorlage(bild, slot):
    x0, x1 = SLOTS[slot]
    return _grau(bild[VORLAGE_Y[0]:VORLAGE_Y[1], x0 + VORLAGE_RAND:x1 - VORLAGE_RAND])


def vorlagen():
    ergebnis = {}
    for p in ORDNER.glob("*.png"):
        name, form = zu_karte(p.stem)
        if name:
            ergebnis[(name, form)] = _aus_icon(p)
    for p in EIGENE.glob("*.png"):
        stamm = re.sub(r"_\d+$", "", p.stem)
        name, _, form = stamm.partition("__")
        ergebnis[(name, form) if (name, form) not in ergebnis or p.stem == stamm else (name, form, p.stem)] = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
    return ergebnis


def unbekannt_merken(bild, slot):
    UNBEKANNT.mkdir(parents=True, exist_ok=True)
    neu = _vorlage(bild, slot)
    for p in UNBEKANNT.glob("*.png"):
        alt = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if alt is not None and alt.shape == neu.shape and _aehnlichkeit(_suchbereich(bild, slot), alt) > 0.8:
            return
    cv2.imwrite(str(UNBEKANNT / f"{len(list(UNBEKANNT.glob('*.png')))}.png"), neu)


def _aehnlichkeit(bereich, vorlage):
    th, tw = vorlage.shape
    hoehe, breite = bereich.shape[0] - th + 1, bereich.shape[1] - tw + 1
    if hoehe < 1 or breite < 1:
        return -1.0
    karten = []
    for by in range(BLOECKE):
        for bx in range(BLOECKE):
            y0, y1 = by * th // BLOECKE, (by + 1) * th // BLOECKE
            x0, x1 = bx * tw // BLOECKE, (bx + 1) * tw // BLOECKE
            block = vorlage[y0:y1, x0:x1]
            if block.std() < 12:
                continue
            k = cv2.matchTemplate(bereich, block, cv2.TM_CCOEFF_NORMED)
            karten.append(k[y0:y0 + hoehe, x0:x0 + breite])
    if len(karten) < 6:
        return -1.0
    stapel = np.stack(karten)
    halb = len(karten) // 2
    return float((-np.partition(-stapel, halb - 1, axis=0)[:halb]).mean(axis=0).max())


class HandErkennung:
    def __init__(self, erlaubt=None):
        self.alle = vorlagen()
        self.erlaubt = {k: v for k, v in self.alle.items() if k[0] in erlaubt} if erlaubt else None
        self.deck = {}
        self.gesehen = Counter()
        self.merker = [None] * 4
        self.klein = {k: cv2.resize(v, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for k, v in self.alle.items()}

    def _vorauswahl(self, bereich, anzahl=12, quelle=None):
        quelle = quelle or self.alle
        b = cv2.resize(bereich, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        grob = {k: float(cv2.matchTemplate(b, self.klein[k], cv2.TM_CCOEFF_NORMED).max()) for k in quelle if self.klein[k].shape[0] <= b.shape[0] and self.klein[k].shape[1] <= b.shape[1]}
        beste = sorted(grob, key=grob.get, reverse=True)[:anzahl]
        return {k: quelle[k] for k in beste}

    def neues_spiel(self):
        self.deck = {}
        self.gesehen = Counter()

    def _slot(self, bild, slot):
        bereich = _suchbereich(bild, slot)
        if _leer(bild, slot):
            self.merker[slot] = None
            return None, "", 0.0
        klein = cv2.resize(bereich, (24, 24)).astype(np.int16)
        alt = self.merker[slot]
        if alt is not None and np.abs(alt[0] - klein).mean() < 6:
            return alt[1]
        ergebnis = self._erkennen(bild, slot, bereich)
        self.merker[slot] = (klein, ergebnis)
        return ergebnis

    def _erkennen(self, bild, slot, bereich):
        kandidaten = self._vorauswahl(bereich, 5, self.erlaubt) if self.erlaubt else (self.deck if len({k[0] for k in self.deck}) >= 8 else self._vorauswahl(bereich))
        werte = {k: _aehnlichkeit(bereich, v) for k, v in kandidaten.items()}
        if not werte:
            return None, "", 0.0
        bester = max(werte, key=werte.get)
        if werte[bester] < SCHWELLE:
            if not _leer(bild, slot) and spielbar(bild, slot):
                unbekannt_merken(bild, slot)
            return None, "", werte[bester]
        if werte[bester] > 0.75:
            self.gesehen[bester] += 1
            if self.gesehen[bester] >= 3:
                self.deck[bester] = self.alle[bester]
        return bester[0], bester[1], werte[bester]

    def hand(self, bild):
        ergebnis = []
        for i in range(4):
            name, form, wert = self._slot(bild, i)
            ergebnis.append((name, wert, name is not None and spielbar(bild, i), form))
        return ergebnis


def _leer(bild, slot):
    x0, x1 = SLOTS[slot]
    ausschnitt = bild[VORLAGE_Y[0]:VORLAGE_Y[1], x0 + VORLAGE_RAND:x1 - VORLAGE_RAND]
    b, g, r = (ausschnitt[:, :, i].mean() for i in range(3))
    return _grau(ausschnitt).std() < 18 and b > r + 40


def spielbar(bild, slot):
    x0, x1 = SLOTS[slot]
    hsv = cv2.cvtColor(bild[VORLAGE_Y[0]:VORLAGE_Y[1], x0 + VORLAGE_RAND:x1 - VORLAGE_RAND], cv2.COLOR_BGR2HSV)
    return float(hsv[:, :, 1].mean()) > 60


def elixier(bild):
    zeile = bild[ELIXIER_Y[0]:ELIXIER_Y[1]].mean(axis=0)
    b, g, r = zeile[:, 0], zeile[:, 1], zeile[:, 2]
    pink = np.where((r > 150) & (b > 150) & (g < 110))[0]
    pink = pink[pink >= 150]
    if not len(pink):
        return 0.0
    return round(max(0.0, min(10.0, (pink[-1] - ELIXIER_X0) / ELIXIER_PRO)), 1)
