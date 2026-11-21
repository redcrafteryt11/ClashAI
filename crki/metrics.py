import time
from collections import defaultdict, deque


class Metrics:
    def __init__(self, distance=15.0):
        self.scores = defaultdict(lambda: deque(maxlen=500))
        self.distance = distance
        self.recent = time.time()

    def record(self, name, ms):
        self.scores[name].append(ms)

    def report(self):
        if time.time() - self.recent < self.distance:
            return None
        self.recent = time.time()
        parts = []
        for name, w in self.scores.items():
            if w:
                r = sorted(w)
                parts.append(f"{name} {sum(r) / len(r):.0f}/{r[int(len(r) * 0.95)]:.0f}")
        return "         Timing in ms (avg/slowest 5 %): " + ", ".join(parts) if parts else None
