import time
from dataclasses import replace

RADIUS = 4.0
ERZEUGER = {"Witch": ({"Skeletons"}, 3.5, None), "Graveyard": ({"Skeletons"}, 4.5, 11.0), "Tombstone": ({"Skeletons"}, 3.0, None)}
VERWECHSELT = {"Bowler": {"ElixirGolem", "Golem", "IceGolemite", "ElectroGiant", "Giant", "GiantSkeleton", "Pekka", "MegaKnight"}, "Witch": {"Musketeer", "WitchMother", "DarkWitch", "Wizard"}, "SkeletonWarriors": {"Barbarians", "Knight", "Skeletons", "SkeletonArmy", "EliteBarbarians"}}
FRISCH = 4.0
HALTEN = 2.0
NEU = 8.0


class EigeneSpur:
    def __init__(self):
        self.spuren = []

    def gelegt(self, name, x, y):
        self.spuren.append([name, x, y, time.time(), time.time()])

    def _kind(self, e, jetzt):
        for s in self.spuren:
            regel = ERZEUGER.get(s[0])
            if regel and e.name in regel[0] and abs(s[1] - e.x) < regel[1] and abs(s[2] - e.y) < regel[1] and (regel[2] is None or jetzt - s[4] < regel[2]):
                return True
        return False

    def _passt(self, s, e, jetzt):
        if s[0] == e.name or e.name in VERWECHSELT.get(s[0], ()):
            return True
        return jetzt - s[4] < FRISCH and e.y >= 16.5 and abs(s[1] - e.x) < 2.0 and abs(s[2] - e.y) < 2.5 and s[0] not in ("Graveyard", "Arrows", "Snowball")

    def zuordnen(self, erkannt):
        jetzt = time.time()
        self.spuren = [s for s in self.spuren if jetzt - s[3] < (NEU if s[3] > jetzt - NEU else HALTEN)]
        ergebnis = []
        for e, box, sicher in erkannt:
            treffer = next((s for s in self.spuren if self._passt(s, e, jetzt) and abs(s[1] - e.x) < RADIUS and abs(s[2] - e.y) < RADIUS), None)
            if treffer:
                treffer[1:4] = [e.x, e.y, jetzt]
                e = replace(e, name=treffer[0], eigen=True)
            elif not e.eigen and self._kind(e, jetzt):
                e = replace(e, eigen=True)
                self.spuren.append([e.name, e.x, e.y, jetzt, jetzt])
            ergebnis.append((e, box, sicher))
        return ergebnis
