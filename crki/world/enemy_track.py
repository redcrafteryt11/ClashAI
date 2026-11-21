import json
import os
import time
from collections import deque
from pathlib import Path
from dataclasses import dataclass, field, replace
from crki.cards import all_cards

RADIUS = 2.5
LOSE = 0.4
HITS = 2
INSTANT = 0.8
PARAMS = Path(__file__).resolve().parents[2] / "data" / "model" / "tracking.json"
ALPHA, BETA = json.loads(PARAMS.read_text()) if PARAMS.exists() else (0.65, 0.15)
RECORD = Path(__file__).resolve().parents[2] / "data" / "debug" / "tracks.jsonl"
MAX_PREDICTION = 1.6
DEEP = 19.5
APPEARING = {"Miner", "MightyMiner", "GoblinDrill", "Goblins", "SpearGoblins", "Skeletons", "Bats", "GoblinBarrel"}


def _speed(name):
    k = all_cards().get(name)
    return (k.speed if k and k.speed else 60) / 60


@dataclass
class Track:
    id: int
    unit: object
    vx: float
    vy: float
    timestamp: float
    hits: int = 1
    start_y: float = 0.0
    first: float = field(default_factory=time.time)
    history: deque = field(default_factory=lambda: deque(maxlen=30))

    @property
    def credible(self):
        return self.start_y < DEEP or self.unit.name in APPEARING or self.hits >= 6

    def confident(self, seconds):
        return seconds + time.time() - self.timestamp <= MAX_PREDICTION

    def soon(self, seconds):
        e = self.unit
        t = min(seconds + time.time() - self.timestamp, MAX_PREDICTION)
        return min(max(e.x + self.vx * t, 0.5), 17.5), min(max(e.y + self.vy * t, 0.5), 31.0)


class EnemyTracker:
    def __init__(self):
        self.tracks = []
        self.next_one = 0
        self.game = int(time.time())
        self.file = open(RECORD, "a") if os.environ.get("CRKI_TRACKS", "1") == "1" and RECORD.parent.exists() else None

    def _fitting(self, free, e):
        close = [s for s in free if s.unit.name == e.name and abs(s.unit.x - e.x) < RADIUS and abs(s.unit.y - e.y) < RADIUS]
        return min(close, key=lambda s: abs(s.unit.x - e.x) + abs(s.unit.y - e.y), default=None)

    def update(self, units, confidences=None):
        now = time.time()
        free = list(self.tracks)
        confidences = confidences or [0.0] * len(units)
        for e, confident in zip(units, confidences):
            if e.own or e.spell:
                continue
            s = self._fitting(free, e)
            if self.file:
                self.file.write(f"{self.game} {e.name} {now:.3f} {e.x:.2f} {e.y:.2f}\n")
            if not s:
                self.tracks.append(Track(self.next_one, e, 0.0, _speed(e.name), now, HITS if confident >= INSTANT else 1, e.y))
                self.next_one += 1
                continue
            free.remove(s)
            dt = max(now - s.timestamp, 0.02)
            limit = _speed(e.name) * 1.5
            px, py = s.unit.x + s.vx * dt, s.unit.y + s.vy * dt
            fx, fy = e.x - px, e.y - py
            beta = BETA * (1.5 if _speed(e.name) >= 1.5 else 1.0)
            s.vx = max(-limit, min(limit, s.vx + beta * fx / dt))
            s.vy = max(-limit, min(limit, s.vy + beta * fy / dt))
            s.history.append((now, e.x, e.y))
            old = next((v for v in s.history if now - v[0] <= 0.6), None)
            if old and now - old[0] >= 0.4 and abs(e.x - old[1]) + abs(e.y - old[2]) < 0.3 * _speed(e.name) * (now - old[0]):
                s.vx *= 0.5
                s.vy *= 0.5
            short = next((v for v in s.history if now - v[0] <= 0.35), None)
            if short and now - short[0] >= 0.25:
                mx, my = (e.x - short[1]) / (now - short[0]), (e.y - short[2]) / (now - short[0])
                v, m = (s.vx ** 2 + s.vy ** 2) ** 0.5, (mx ** 2 + my ** 2) ** 0.5
                if v > 0.3 and m > 0.5 * _speed(e.name) and (s.vx * mx + s.vy * my) / (v * m) < 0.5:
                    s.vx, s.vy = max(-limit, min(limit, mx)), max(-limit, min(limit, my))
            s.unit = replace(e, x=px + ALPHA * fx, y=py + ALPHA * fy)
            s.timestamp, s.hits = now, s.hits + 1
        self.tracks = [s for s in self.tracks if now - s.timestamp < LOSE]
        return [s for s in self.tracks if s.hits >= HITS and s.credible]
