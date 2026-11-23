import re
from crki.brain.general import _worth, CENTER_X
from crki.brain.rules import BRIDGE_Y, Move, clamp_place
from crki.cards import all_cards

WATCH_Y = 8.0
FULL = 9.5
LEAK_WAIT = 0.8
IDLE = ("Giant", "Witch", "Bowler", "Guards")
FULL_RESERVE = 5
GIANT_BRIDGE = 8.0
BACK_Y = 29.5


def _k(name):
    return all_cards().get(name)


def foes(state):
    return [e for e in state.units if not e.own and not e.spell and _k(e.name) and e.y >= WATCH_Y and not (_k(e.name).building and e.y < BRIDGE_Y)]


def reserve(state):
    near = foes(state)
    if not near:
        return 0
    worth = _worth(near)
    tank = any(_k(e.name).hp >= 2500 for e in near)
    if worth >= 8 or (tank and len(near) >= 2):
        return 7
    if any(_k(e.name).targets_buildings for e in near):
        return 4
    return 3 if worth >= 4 else 0


def _quiet_side(state):
    near = foes(state)
    left = sum(e.x < CENTER_X for e in near)
    return 5.5 if left <= len(near) - left else 12.5


def idle(state):
    need = reserve(state)
    if state.elixir >= FULL:
        need = min(need, FULL_RESERVE)
    elif need >= 7:
        return None
    x = _quiet_side(state)
    for name in IDLE:
        k = _k(name)
        if name in state.hand and k and k.cost <= state.elixir and state.elixir - k.cost >= need:
            return Move(name, *clamp_place(x, BACK_Y), f"Elixir full, {name} in the back (reserve {need})")
    return None


def _wait(move):
    m = re.search(r"wait (\d+)%", move.reason)
    return int(m.group(1)) / 100 if m else 0.0


def _snap(move):
    x, y = move.x, move.y
    if move.card == "Bowler" and (x < 3.5 or x > 14.5 or y > 26):
        side = -1 if x < CENTER_X else 1
        x, y = CENTER_X + side * 2.5, min(max(y, 21.5), 23.5)
    elif move.card == "Giant" and 6.5 <= x <= 11.5 and y >= 23.0:
        x, y = (5.5 if x < CENTER_X else 12.5), BACK_Y
    elif move.card == "Witch" and y > 27:
        x, y = (5.5 if x < CENTER_X else 12.5), 28.0
    if (x, y) == (move.x, move.y):
        return move
    return Move(move.card, *clamp_place(x, y), move.reason + " (moved)", move.goal)


def adjust(move, state):
    if not move or not move.reason.startswith("Replay"):
        return move
    if _wait(move) >= LEAK_WAIT:
        return idle(state) if state.elixir >= FULL - 0.6 else None
    k = _k(move.card)
    if not k:
        return move
    if move.card == "Giant" and state.elixir < GIANT_BRIDGE:
        return None
    move = _snap(move)
    offensive = move.card == "Giant" or (not k.spell and move.y < 20.0)
    if offensive and state.elixir - k.cost < reserve(state):
        return None
    return move


TOWER_DPS = 53.0
OWN_TOWERS = ((3.5, 23.0), (14.5, 23.0))
TOWER_RANGE = 7.5
BIG_HP = 1200
SAVE = {"Tesla": "ground", "Witch": "air"}


class Health:
    def __init__(self):
        self.shot = {}
        self.last = None

    def update(self, tracks, now):
        dt = 0.0 if self.last is None else min(now - self.last, 0.5)
        self.last = now
        alive = {s.id for s in tracks}
        for tx, ty in OWN_TOWERS:
            inside = [s for s in tracks if (s.unit.x - tx) ** 2 + (s.unit.y - ty) ** 2 <= TOWER_RANGE ** 2]
            for s in inside:
                self.shot[s.id] = self.shot.get(s.id, 0.0) + dt / len(inside)
        self.shot = {i: v for i, v in self.shot.items() if i in alive}

    def left(self, s):
        k = _k(s.unit.name)
        if not k or not k.hp:
            return 1.0
        return max(0.0, 1.0 - self.shot.get(s.id, 0.0) * TOWER_DPS / k.hp)


HEALTH = Health()


def important(name):
    k = _k(name)
    return bool(k) and (k.targets_buildings or k.hp >= BIG_HP)


def _wincons(enemy):
    try:
        deck, locked = enemy.deck, enemy.locked
    except AttributeError:
        return []
    return [n for n in deck if n not in locked and _k(n) and (important(n) or (_k(n).flies and _k(n).cost >= 4))]


def _saved(card, target, enemy):
    need = SAVE.get(card)
    if not need:
        return False
    t = _k(target)
    if need == "ground" and t and t.targets_buildings:
        return False
    if need == "air" and t and t.flies:
        return False
    for n in _wincons(enemy):
        k = _k(n)
        if need == "ground" and k.targets_buildings and not k.flies:
            return True
        if need == "air" and k.flies:
            return True
    return False


def worth(card, s, state):
    k, t = _k(card), _k(s.unit.name)
    if not k or not t or k.spell:
        return True
    left = HEALTH.left(s)
    if left < 0.25 and k.cost >= 3:
        return False
    if not important(s.unit.name):
        same = sum(1 for e in state.units if not e.own and e.name == s.unit.name and abs(e.x - s.unit.x) < 3 and abs(e.y - s.unit.y) < 3)
        value = t.cost * left * min(same / max(t.count, 1), 1.0)
        if k.cost > value + 1.5:
            return False
    return not _saved(card, s.unit.name, state.enemy)


def check_value(move, state, tracks):
    if not move or move.card == "Graveyard" or move.reason.startswith(("Replay", "Elixir full")):
        return move
    m = re.search(r"(?:pulls|shoots|vs) (\w+)", move.reason)
    if not m:
        return move
    name = m.group(1)
    near = [s for s in tracks if s.unit.name == name]
    if not near:
        return move
    s = min(near, key=lambda s: (s.unit.x - move.x) ** 2 + (s.unit.y - move.y) ** 2)
    return move if worth(move.card, s, state) else None
