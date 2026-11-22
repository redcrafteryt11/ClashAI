import time
from crki.cards import all_cards

LOCK = 9.0
CHILDREN = {
    "GoblinHut": {"SpearGoblins"},
    "Tombstone": {"Skeletons"},
    "Witch": {"Skeletons"},
    "DarkWitch": {"Bats"},
    "BarbarianHut": {"Barbarians"},
    "FirespiritHut": {"FireSpirits"},
    "GoblinCage": {"AngryBarbarians"},
    "GoblinDrill": {"Goblins"},
    "SkeletonKing": {"Skeletons"},
}


class EnemyObserver:
    def __init__(self, enemy):
        self.enemy = enemy
        self.last_time = {}

    def update(self, detected, own=()):
        now = time.time()
        visible = {e.name for e, _, _ in detected if not e.own}
        children = set().union(*(CHILDREN.get(n, set()) for n in visible | {n for n, t in self.last_time.items() if now - t < 30 and n in CHILDREN}))
        new = []
        for e, _, confident in detected:
            n = e.name
            if e.own or (e.y >= 16 and not e.spell) or confident < 0.6 or n not in all_cards() or n in children or n in own:
                continue
            if now - self.last_time.get(n, 0) > LOCK:
                if self.enemy.plays(n):
                    new.append((n, e.x, e.y))
            self.last_time[n] = now
        return new
