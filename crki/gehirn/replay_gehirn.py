import time
from dataclasses import replace
from pathlib import Path
import torch

torch.set_num_threads(2)
from crki.gehirn.regeln import Zug, platz
from crki.karten import alle
from crki.deck import DECK as DECK_INFO, datei
from crki.replay.merkmale import BREITE, DECK, KOSTEN, merkmale, vokabel_laden
from crki.replay.netz import ReplayGehirn
from crki.sehen.kartennamen import lesbar, zu_karte
from crki.zeiten import bis_wirkung

MODELL = datei("gehirn")
WINCON = set(DECK_INFO["wincon"])
ZIEL_ZAUBER = set(DECK_INFO["ziel_zauber"])
SPIELEN_AB = 0.4
VOLL = 8.5




def _gegner(lage, vorhalt=0.0):
    feinde = [e for e in lage.einheiten if not e.eigen and e.name in alle() and not alle()[e.name].zauber and not alle()[e.name].gebaeude]
    return [replace(e, y=min(e.y + min(alle()[e.name].tempo / 60 * vorhalt, 3.0), 31.0)) if e.y >= 10 else e for e in feinde]


def ziel(karte, lage):
    feinde = _gegner(lage, bis_wirkung(zu_karte(karte)[0]))
    if karte == "the-log":
        boden = [e for e in feinde if not e.luft and e.y >= 12]
        if not boden:
            return None
        e = max(boden, key=lambda e: e.y)
        return e.x, min(e.y + 1.5, 31.0)
    if karte in ("arrows", "giant-snowball"):
        radius = 16.0 if karte == "arrows" else 6.25
        beste, wert = None, 0
        for e in feinde:
            nah = []
            for f in feinde:
                if (f.x - e.x) ** 2 + (f.y - e.y) ** 2 <= radius and all(abs(f.x - g.x) + abs(f.y - g.y) > 0.8 for g in nah):
                    nah.append(f)
            w = sum(alle()[f.name].kosten for f in nah)
            schwarm = sum(alle()[f.name].schwarm for f in nah)
            if (schwarm >= 2 or len(nah) >= 3 or len(nah) >= 2 and w >= 6) and w > wert:
                beste, wert = (sum(f.x for f in nah) / len(nah), sum(f.y for f in nah) / len(nah)), w
        return beste
    if karte == "fireball":
        beste, wert = None, 0
        for e in feinde:
            nah = [f for f in feinde if (f.x - e.x) ** 2 + (f.y - e.y) ** 2 <= 6.25]
            w = sum(alle()[f.name].kosten for f in nah)
            stuetze = any(4 <= alle()[f.name].kosten <= 5 and alle()[f.name].fern for f in nah)
            if (len(nah) >= 2 and w >= 5 or stuetze) and w > wert:
                beste, wert = (sum(f.x for f in nah) / len(nah), sum(f.y for f in nah) / len(nah)), w
        return beste
    return True


class ReplayEntscheider:
    def __init__(self):
        daten = torch.load(MODELL, map_location="cpu")
        self.netz = ReplayGehirn(daten["vokabel"])
        self.netz.load_state_dict(daten["netz"])
        self.netz.eval()
        self.vokabel = vokabel_laden()
        self.zu_schluessel = {}
        self.kosten = {}
        for k in self.vokabel:
            rf, _ = zu_karte(k)
            if rf:
                self.zu_schluessel.setdefault(rf, k)
                if rf in alle():
                    self.kosten[k] = alle()[rf].kosten
        self.neues_spiel()

    def neues_spiel(self):
        self.merker = None
        self.zuege = []
        self.letzte_info = 0

    def merken(self, name, x, y, zeit, eigen):
        schluessel = self.zu_schluessel.get(name)
        if schluessel:
            self.zuege.append({"karte": schluessel, "seite": 0 if eigen else 1, "x": x, "y": y, "zeit": zeit})

    def entscheide(self, lage, zeit, angriff=True):
        schluessel = (len(self.zuege), tuple(sorted(lage.hand)), int(lage.elixier * 2), angriff, len([e for e in lage.einheiten if not e.eigen]))
        if self.merker and self.merker[0] == schluessel and time.time() - self.merker[1] < 0.25:
            return self.merker[2]
        zug = self._entscheide(lage, zeit, angriff)
        self.merker = (schluessel, time.time(), zug)
        return zug

    def _entscheide(self, lage, zeit, angriff=True):
        spielbar = {self.zu_schluessel.get(n) for n in lage.hand}
        hand = [1.0 if k in spielbar else 0.0 for k in DECK]
        karten, ereignisse, allgemein = merkmale(self.zuege, zeit, self.vokabel, self.kosten, hand, lage.elixier, lage.gegner.elixier)
        k, e, a = (torch.from_numpy(v).unsqueeze(0) for v in (karten, ereignisse, allgemein))
        with torch.no_grad():
            z = self.netz.zustand(k, e, a)
            wahl = self.netz.wahl(z)[0]
            gezwungen = 1 - float(torch.softmax(wahl, 0)[len(DECK)]) < SPIELEN_AB
            for i, karte in enumerate(DECK):
                if gezwungen and (alle()[zu_karte(karte)[0]].zauber or alle()[zu_karte(karte)[0]].gebaeude):
                    wahl[i] = -1e9
                if karte not in spielbar or KOSTEN[karte] > lage.elixier + 0.2 or (not angriff and karte in WINCON) or ziel(karte, lage) is None:
                    wahl[i] = -1e9
            p = torch.softmax(wahl, 0)
            warten = float(p[len(DECK)])
            beste = int(p[: len(DECK)].argmax())
            if wahl[beste] < -1e8:
                return None
            info = ", ".join(f"{zu_karte(k)[0]} {float(p[i]):.0%}" for i, k in enumerate(DECK) if k in spielbar)
            if 1 - warten < SPIELEN_AB and lage.elixier < VOLL:
                if time.time() - self.letzte_info > 3:
                    self.letzte_info = time.time()
                    print(lesbar(f"         wartet ({warten:.0%}), {info} | erkannt: {lage.hand}"))
                return None
            ort = self.netz.ort(torch.cat([z, self.netz.wahl_einbettung(torch.tensor([beste]))], -1))[0]
        karte = DECK[beste]
        name, _ = zu_karte(karte)
        zauber = alle()[name].zauber
        if not zauber:
            ort[: 17 * BREITE] = -1e9
        if karte == "graveyard":
            ort[15 * BREITE:] = -1e9
        feld = int(ort.argmax())
        x, y = feld % BREITE + 0.5, feld // BREITE + 0.5
        if karte == "graveyard":
            x, y = (3.0 if x < 9 else 15.0), 6.0
        elif karte in ZIEL_ZAUBER:
            x, y = ziel(karte, lage)
        elif karte == "hog-rider":
            x, y = (3.5 if x < 9 else 14.5), 17.5
        if not zauber:
            x, y = min(max(x, 1.5), 16.5), min(y, 28.0)
        return Zug(name, *platz(x, y, zauber), f"Replay, warten {warten:.0%} | {info}")
