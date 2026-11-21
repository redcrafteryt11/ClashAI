import time
from crki.cards import all_cards

THRESHOLD = {"Arrows": 4.0, "Snowball": 2.7}
EMERGENCY = {"Arrows": 3.0, "Snowball": 1.5}
WAVES = {"Arrows": 3.0, "Snowball": 1.0}
LOCK = 2.5
_locks = []


def _enemies(units):
    return [e for e in units if not e.own and e.name in all_cards() and not all_cards()[e.name].spell and not all_cards()[e.name].building]


def worth(name, units, x, y):
    z = all_cards()[name]
    hit = []
    for e in _enemies(units):
        if (e.x - x) ** 2 + (e.y - y) ** 2 <= z.splash ** 2 and all(g.name != e.name or abs(g.x - e.x) + abs(g.y - e.y) > 0.6 for g in hit):
            hit.append(e)
    count = {}
    for e in hit:
        count[e.name] = count.get(e.name, 0) + 1
    total_sum = 0.0
    for n, c in count.items():
        k = all_cards()[n]
        total_sum += k.cost * min(c / max(k.count, 1), 1) * min(1, WAVES[name] * z.damage / max(k.hp, 1))
    emergency = any(e.y >= 19.0 or all_cards()[e.name].targets_buildings and e.y >= 16.5 for e in hit)
    return total_sum, emergency


def locked(x, y):
    now = time.time()
    _locks[:] = [s for s in _locks if s[2] > now]
    return any((x - sx) ** 2 + (y - sy) ** 2 <= (r + 1.0) ** 2 for sx, sy, _, r in _locks)


def verify(move, units):
    if not move or move.card not in THRESHOLD:
        return move
    if locked(move.x, move.y):
        return None
    if "GoblinBarrel" not in move.reason:
        w, emergency = worth(move.card, units, move.x, move.y)
        if w < THRESHOLD[move.card] and not (emergency and w >= EMERGENCY[move.card]):
            return None
    _locks.append((move.x, move.y, time.time() + LOCK, all_cards()[move.card].splash))
    return move
