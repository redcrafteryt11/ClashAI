import time
from collections import defaultdict, deque


class Messung:
    def __init__(self, abstand=15.0):
        self.werte = defaultdict(lambda: deque(maxlen=500))
        self.abstand = abstand
        self.letzte = time.time()

    def eintragen(self, name, ms):
        self.werte[name].append(ms)

    def bericht(self):
        if time.time() - self.letzte < self.abstand:
            return None
        self.letzte = time.time()
        teile = []
        for name, w in self.werte.items():
            if w:
                r = sorted(w)
                teile.append(f"{name} {sum(r) / len(r):.0f}/{r[int(len(r) * 0.95)]:.0f}")
        return "         Tempo in ms (Schnitt/langsamste 5 %): " + ", ".join(teile) if teile else None
