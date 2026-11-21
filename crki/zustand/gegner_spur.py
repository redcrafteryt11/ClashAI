import json
import os
import time
from collections import deque
from pathlib import Path
from dataclasses import dataclass, field, replace
from crki.karten import alle

RADIUS = 2.5
VERLIEREN = 0.4
TREFFER = 2
SOFORT = 0.8
PARAMETER = Path(__file__).resolve().parents[2] / "daten" / "modell" / "tracking.json"
ALPHA, BETA = json.loads(PARAMETER.read_text()) if PARAMETER.exists() else (0.65, 0.15)
AUFZEICHNEN = Path(__file__).resolve().parents[2] / "daten" / "debug" / "spuren.jsonl"
MAX_VORHERSAGE = 1.6
TIEF = 19.5
AUFTAUCHEN = {"Miner", "MightyMiner", "GoblinDrill", "Goblins", "SpearGoblins", "Skeletons", "Bats", "GoblinBarrel"}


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
    start_y: float = 0.0
    erstes: float = field(default_factory=time.time)
    verlauf: deque = field(default_factory=lambda: deque(maxlen=30))

    @property
    def glaubwuerdig(self):
        return self.start_y < TIEF or self.einheit.name in AUFTAUCHEN or self.treffer >= 6

    def sicher(self, sekunden):
        return sekunden + time.time() - self.zeit <= MAX_VORHERSAGE

    def bald(self, sekunden):
        e = self.einheit
        t = min(sekunden + time.time() - self.zeit, MAX_VORHERSAGE)
        return min(max(e.x + self.vx * t, 0.5), 17.5), min(max(e.y + self.vy * t, 0.5), 31.0)


class GegnerSpur:
    def __init__(self):
        self.spuren = []
        self.naechste = 0
        self.spiel = int(time.time())
        self.datei = open(AUFZEICHNEN, "a") if os.environ.get("CRKI_SPUREN", "1") == "1" and AUFZEICHNEN.parent.exists() else None

    def _passend(self, frei, e):
        nah = [s for s in frei if s.einheit.name == e.name and abs(s.einheit.x - e.x) < RADIUS and abs(s.einheit.y - e.y) < RADIUS]
        return min(nah, key=lambda s: abs(s.einheit.x - e.x) + abs(s.einheit.y - e.y), default=None)

    def update(self, einheiten, sicherheiten=None):
        jetzt = time.time()
        frei = list(self.spuren)
        sicherheiten = sicherheiten or [0.0] * len(einheiten)
        for e, sicher in zip(einheiten, sicherheiten):
            if e.eigen or e.zauber:
                continue
            s = self._passend(frei, e)
            if self.datei:
                self.datei.write(f"{self.spiel} {e.name} {jetzt:.3f} {e.x:.2f} {e.y:.2f}\n")
            if not s:
                self.spuren.append(Spur(self.naechste, e, 0.0, _tempo(e.name), jetzt, TREFFER if sicher >= SOFORT else 1, e.y))
                self.naechste += 1
                continue
            frei.remove(s)
            dt = max(jetzt - s.zeit, 0.02)
            grenze = _tempo(e.name) * 1.5
            px, py = s.einheit.x + s.vx * dt, s.einheit.y + s.vy * dt
            fx, fy = e.x - px, e.y - py
            beta = BETA * (1.5 if _tempo(e.name) >= 1.5 else 1.0)
            s.vx = max(-grenze, min(grenze, s.vx + beta * fx / dt))
            s.vy = max(-grenze, min(grenze, s.vy + beta * fy / dt))
            s.verlauf.append((jetzt, e.x, e.y))
            alt = next((v for v in s.verlauf if jetzt - v[0] <= 0.6), None)
            if alt and jetzt - alt[0] >= 0.4 and abs(e.x - alt[1]) + abs(e.y - alt[2]) < 0.3 * _tempo(e.name) * (jetzt - alt[0]):
                s.vx *= 0.5
                s.vy *= 0.5
            kurz = next((v for v in s.verlauf if jetzt - v[0] <= 0.35), None)
            if kurz and jetzt - kurz[0] >= 0.25:
                mx, my = (e.x - kurz[1]) / (jetzt - kurz[0]), (e.y - kurz[2]) / (jetzt - kurz[0])
                v, m = (s.vx ** 2 + s.vy ** 2) ** 0.5, (mx ** 2 + my ** 2) ** 0.5
                if v > 0.3 and m > 0.5 * _tempo(e.name) and (s.vx * mx + s.vy * my) / (v * m) < 0.5:
                    s.vx, s.vy = max(-grenze, min(grenze, mx)), max(-grenze, min(grenze, my))
            s.einheit = replace(e, x=px + ALPHA * fx, y=py + ALPHA * fy)
            s.zeit, s.treffer = jetzt, s.treffer + 1
        self.spuren = [s for s in self.spuren if jetzt - s.zeit < VERLIEREN]
        return [s for s in self.spuren if s.treffer >= TREFFER and s.glaubwuerdig]
