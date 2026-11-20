import time
from dataclasses import replace

RADIUS = 4.0
HALTEN = 2.0
NEU = 8.0


class EigeneSpur:
    def __init__(self):
        self.spuren = []

    def gelegt(self, name, x, y):
        self.spuren.append([name, x, y, time.time()])

    def zuordnen(self, erkannt):
        jetzt = time.time()
        self.spuren = [s for s in self.spuren if jetzt - s[3] < (NEU if s[3] > jetzt - NEU else HALTEN)]
        ergebnis = []
        for e, box, sicher in erkannt:
            treffer = next((s for s in self.spuren if s[0] == e.name and abs(s[1] - e.x) < RADIUS and abs(s[2] - e.y) < RADIUS), None)
            if treffer:
                treffer[1:] = [e.x, e.y, jetzt]
                e = replace(e, eigen=True)
            ergebnis.append((e, box, sicher))
        return ergebnis
