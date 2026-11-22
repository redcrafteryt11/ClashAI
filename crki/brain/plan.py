import re
from crki.brain.general import _worth, CENTER_X
from crki.brain.rules import BRIDGE_Y, Move, clamp_place
from crki.cards import all_cards

WATCH_Y = 8.0
FULL = 9.5
LEAK_WAIT = 0.8
IDLE = ("Giant", "Witch", "Bowler", "SkeletonWarriors")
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
    if need >= 7:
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
    if _wait(move) >= LEAK_WAIT and state.elixir >= FULL - 0.6:
        return idle(state)
    k = _k(move.card)
    if not k:
        return move
    move = _snap(move)
    offensive = move.card == "Giant" or (not k.spell and move.y < 20.0)
    if offensive and state.elixir - k.cost < reserve(state):
        return None
    return move
