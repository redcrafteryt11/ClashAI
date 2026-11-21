import time

LOCK = 4.0


class Threats:
    def __init__(self):
        self.reserved = {}

    def __contains__(self, nr):
        t = self.reserved.get(nr)
        return t is not None and time.time() < t

    def add(self, nr, duration=LOCK):
        self.reserved[nr] = time.time() + duration

    def release(self, nr):
        self.reserved.pop(nr, None)
