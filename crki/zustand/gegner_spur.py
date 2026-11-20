import time
from dataclasses import dataclass
from crki.karten import alle

RADIUS = 2.5
VERLIEREN = 0.4
TREFFER = 2
GLAETTEN = 0.4


def _tempo(name):
    k = alle().get(name)
    return (k.tempo if k and k.tempo else 60) / 60


@dataclass
class Spur:
    id: int
    einheit: object
    vx: float
    vy: float
    zeit: float
    treffer: int = 1

    def bald(self, sekunden):
        e = self.einheit
        return min(max(e.x + self.vx * sekunden, 0.5), 17.5), min(max(e.y + self.vy * sekunden, 0.5), 31.0)


class GegnerSpur:
    def __init__(self):
        self.spuren = []
        self.naechste = 0

    def _passend(self, frei, e):
        nah = [s for s in frei if s.einheit.name == e.name and abs(s.einheit.x - e.x) < RADIUS and abs(s.einheit.y - e.y) < RADIUS]
        return min(nah, key=lambda s: abs(s.einheit.x - e.x) + abs(s.einheit.y - e.y), default=None)

    def update(self, einheiten):
        jetzt = time.time()
        frei = list(self.spuren)
        for e in einheiten:
            if e.eigen or e.zauber:
                continue
            s = self._passend(frei, e)
            if not s:
                self.spuren.append(Spur(self.naechste, e, 0.0, _tempo(e.name), jetzt))
                self.naechste += 1
                continue
            frei.remove(s)
            dt = max(jetzt - s.zeit, 0.02)
            grenze = _tempo(e.name) * 1.5
            vx = max(-grenze, min(grenze, (e.x - s.einheit.x) / dt))
            vy = max(-grenze, min(grenze, (e.y - s.einheit.y) / dt))
            s.vx += (vx - s.vx) * GLAETTEN
            s.vy += (vy - s.vy) * GLAETTEN
            s.einheit, s.zeit, s.treffer = e, jetzt, s.treffer + 1
        self.spuren = [s for s in self.spuren if jetzt - s.zeit < VERLIEREN]
        return [s for s in self.spuren if s.treffer >= TREFFER]
