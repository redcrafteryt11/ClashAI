from collections import Counter
from crki.karten import karte

REGEN = {1: 2.8, 2: 1.4, 3: 2.8 / 3}
MAX = 10.0
DECK = 8
HAND = 4


class Gegner:
    def __init__(self, start=5.0, evo_start=0):
        self.elixier = start
        self.faktor = 1
        self.zug = []
        self.schlange = [None] * HAND
        self.champion_aktiv = None
        self.evo_zaehler = Counter()
        self.evo_start = evo_start
        self.korrekturen = 0

    def tick(self, sekunden):
        self.elixier = min(MAX, self.elixier + sekunden / REGEN[self.faktor])

    def elixier_in(self, sekunden):
        return min(MAX, self.elixier + sekunden / REGEN[self.faktor])

    def _zahlt(self, kosten):
        if kosten > self.elixier + 0.5:
            self.korrekturen += 1
        self.elixier = max(0.0, self.elixier - kosten)

    def spielt(self, name):
        if self.deck_komplett and name not in self.deck:
            return False
        k = karte(name)
        self._zahlt(self.zug and name == "Mirror" and karte(self.zug[-1]).kosten + 1 or k.kosten)
        self._evo(name)
        self.zug.append(name)
        if self.schlange:
            self.schlange.pop(0)
        if k.champion:
            self.champion_aktiv = name
        else:
            self.schlange.append(name)
        return True

    def faehigkeit(self, name):
        self._zahlt(karte(name).faehigkeit_kosten or 0)

    def champion_tot(self):
        if self.champion_aktiv:
            self.schlange.append(self.champion_aktiv)
            self.champion_aktiv = None

    def _evo(self, name):
        if karte(name).evo_zyklen is None:
            return
        if self.evo_bereit(name):
            self.evo_zaehler[name] = -self.evo_start
        else:
            self.evo_zaehler[name] += 1

    def evo_bereit(self, name):
        noetig = karte(name).evo_zyklen
        return noetig is not None and self.evo_zaehler[name] + self.evo_start >= noetig

    @property
    def deck(self):
        return list(dict.fromkeys(self.zug))

    @property
    def deck_komplett(self):
        return len(self.deck) == DECK

    @property
    def gesperrt(self):
        return [k for k in [*self.schlange, self.champion_aktiv] if k]

    @property
    def hand(self):
        if not self.deck_komplett:
            return None
        return [k for k in self.deck if k not in self.gesperrt]

    @property
    def naechste(self):
        return self.schlange[0] if self.schlange else None

    def moegliche_hand(self):
        return self.hand if self.deck_komplett else None

    def hat_in_hand(self, name):
        if name in self.gesperrt:
            return False
        return name in self.hand if self.deck_komplett else None
