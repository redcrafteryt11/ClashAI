from collections import Counter
from crki.cards import card

REGEN = {1: 2.8, 2: 1.4, 3: 2.8 / 3}
MAX = 10.0
DECK = 8
HAND = 4


class Enemy:
    def __init__(self, start=5.0, evo_start=0):
        self.elixir = start
        self.factor = 1
        self.move = []
        self.queue = [None] * HAND
        self.champion_active = None
        self.evo_counter = Counter()
        self.evo_start = evo_start
        self.corrections = 0

    def tick(self, seconds):
        self.elixir = min(MAX, self.elixir + seconds / REGEN[self.factor])

    def elixir_in(self, seconds):
        return min(MAX, self.elixir + seconds / REGEN[self.factor])

    def _counts(self, cost):
        if cost > self.elixir + 0.5:
            self.corrections += 1
        self.elixir = max(0.0, self.elixir - cost)

    def plays(self, name):
        if self.deck_complete and name not in self.deck:
            return False
        k = card(name)
        self._counts(self.move and name == "Mirror" and card(self.move[-1]).cost + 1 or k.cost)
        self._evo(name)
        self.move.append(name)
        if self.queue:
            self.queue.pop(0)
        if k.champion:
            self.champion_active = name
        else:
            self.queue.append(name)
        return True

    def ability(self, name):
        self._counts(card(name).ability_cost or 0)

    def champion_dead(self):
        if self.champion_active:
            self.queue.append(self.champion_active)
            self.champion_active = None

    def _evo(self, name):
        if card(name).evo_cycles is None:
            return
        if self.evo_ready(name):
            self.evo_counter[name] = -self.evo_start
        else:
            self.evo_counter[name] += 1

    def evo_ready(self, name):
        needed = card(name).evo_cycles
        return needed is not None and self.evo_counter[name] + self.evo_start >= needed

    @property
    def deck(self):
        return list(dict.fromkeys(self.move))

    @property
    def deck_complete(self):
        return len(self.deck) == DECK

    @property
    def locked(self):
        return [k for k in [*self.queue, self.champion_active] if k]

    @property
    def hand(self):
        if not self.deck_complete:
            return None
        return [k for k in self.deck if k not in self.locked]

    @property
    def next_one(self):
        return self.queue[0] if self.queue else None

    def possible_hand(self):
        return self.hand if self.deck_complete else None

    def has_in_hand(self, name):
        if name in self.locked:
            return False
        return name in self.hand if self.deck_complete else None
