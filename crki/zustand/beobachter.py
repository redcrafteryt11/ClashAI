import time
from crki.karten import alle

SPERRE = 9.0
KINDER = {
    "GoblinHut": {"SpearGoblins"},
    "Tombstone": {"Skeletons"},
    "Witch": {"Skeletons"},
    "DarkWitch": {"Bats"},
    "BarbarianHut": {"Barbarians"},
    "FirespiritHut": {"FireSpirits"},
    "GoblinCage": {"AngryBarbarians"},
    "GoblinDrill": {"Goblins"},
    "SkeletonKing": {"Skeletons"},
}


class GegnerBeobachter:
    def __init__(self, gegner):
        self.gegner = gegner
        self.zuletzt = {}

    def update(self, erkannt):
        jetzt = time.time()
        sichtbar = {e.name for e, _, _ in erkannt if not e.eigen}
        kinder = set().union(*(KINDER.get(n, set()) for n in sichtbar | {n for n, t in self.zuletzt.items() if jetzt - t < 30 and n in KINDER}))
        neu = []
        for e, _, sicher in erkannt:
            n = e.name
            if e.eigen or (e.y >= 16 and not e.zauber) or sicher < 0.6 or n not in alle() or n in kinder:
                continue
            if jetzt - self.zuletzt.get(n, 0) > SPERRE:
                if self.gegner.spielt(n):
                    neu.append((n, e.x, e.y))
            self.zuletzt[n] = jetzt
        return neu
