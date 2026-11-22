import time
from dataclasses import replace

RADIUS = 4.0
SPAWNERS = {"Witch": ({"Skeletons"}, 3.5, None), "Graveyard": ({"Skeletons"}, 4.5, 11.0), "Tombstone": ({"Skeletons"}, 3.0, None)}
CONFUSED = {"Bowler": {"ElixirGolem", "Golem", "IceGolemite", "ElectroGiant", "Giant", "GiantSkeleton", "Pekka", "MegaKnight"}, "Witch": {"Musketeer", "WitchMother", "DarkWitch", "Wizard"}, "SkeletonWarriors": {"Barbarians", "Knight", "Skeletons", "SkeletonArmy", "EliteBarbarians", "Wallbreakers"}}
FRESH = 4.0
HOLD = 2.0
NEW = 8.0


class OwnTracker:
    def __init__(self):
        self.tracks = []

    def placed(self, name, x, y):
        self.tracks.append([name, x, y, time.time(), time.time()])

    def _child(self, e, now):
        for s in self.tracks:
            rule = SPAWNERS.get(s[0])
            if rule and e.name in rule[0] and abs(s[1] - e.x) < rule[1] and abs(s[2] - e.y) < rule[1] and (rule[2] is None or now - s[4] < rule[2]):
                return True
        return False

    def _matches(self, s, e, now):
        if s[0] == e.name or e.name in CONFUSED.get(s[0], ()):
            return True
        return now - s[4] < FRESH and e.y >= 16.5 and abs(s[1] - e.x) < 2.0 and abs(s[2] - e.y) < 2.5 and s[0] not in ("Graveyard", "Arrows", "Snowball")

    def assign(self, detected):
        now = time.time()
        self.tracks = [s for s in self.tracks if now - s[3] < (NEW if s[3] > now - NEW else HOLD)]
        outcome = []
        for e, box, confident in detected:
            hits = next((s for s in self.tracks if self._matches(s, e, now) and abs(s[1] - e.x) < RADIUS and abs(s[2] - e.y) < RADIUS), None)
            if hits:
                hits[1:4] = [e.x, e.y, now]
                e = replace(e, name=hits[0], own=True)
            elif not e.own and self._child(e, now):
                e = replace(e, own=True)
                self.tracks.append([e.name, e.x, e.y, now, now])
            outcome.append((e, box, confident))
        return outcome
