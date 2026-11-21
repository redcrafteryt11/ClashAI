import time

SPERRE = 4.0


class Bedrohungen:
    def __init__(self):
        self.reserviert = {}

    def __contains__(self, nr):
        t = self.reserviert.get(nr)
        return t is not None and time.time() < t

    def add(self, nr, dauer=SPERRE):
        self.reserviert[nr] = time.time() + dauer

    def freigeben(self, nr):
        self.reserviert.pop(nr, None)
