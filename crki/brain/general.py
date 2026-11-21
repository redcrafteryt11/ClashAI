from crki.brain.push import evaluate
from crki.brain.rules import BRIDGE_Y, Move, clamp_place
from crki.cards import all_cards, card

WARNING_Y = 12.5
LEFT_X, RIGHT_X, CENTER_X = 3.5, 14.5, 9.0
ANTI_TANK = {"InfernoTower", "InfernoDragon", "MiniPekka", "Pekka", "Hunter", "Assassin", "Prince", "DarkPrince", "SkeletonArmy", "Guards", "Barbarians", "GoblinGang"}
PUSH_READY = 9.3


def _k(name):
    return card(name) if name in all_cards() else None


def _playable(state):
    return [card(n) for n in state.hand if n in all_cards() and card(n).cost <= state.elixir]


def _enemies(state):
    return [e for e in state.units if not e.own and not e.spell and _k(e.name) and not (_k(e.name).building and e.y < BRIDGE_Y)]


def _group(units, goal, distance=2.5):
    return [e for e in units if abs(e.x - goal.x) < distance and abs(e.y - goal.y) < distance]


def _worth(group):
    count = {}
    for e in group:
        count[e.name] = count.get(e.name, 0) + 1
    return sum(_k(n).cost * min(c / max(_k(n).count, 1), 1) for n, c in count.items())


def before_tower(x, y, now_y):
    if y > 21.0 and (abs(x - LEFT_X) < 2.5 or abs(x - RIGHT_X) < 2.5):
        return max(21.0, now_y)
    return y


def _lead(e, seconds=0.8):
    k = _k(e.name)
    speed = (k.speed if k else 60) / 60
    return e.x, before_tower(e.x, min(e.y + speed * seconds, 31), e.y)


def building_spot(x, y):
    side = 1 if x >= CENTER_X else -1
    if y < 18.0:
        return CENTER_X + side * 1.0, 20.0
    return x - side * 2.5, min(y + 1.5, 23.0)


def _move(k, x, y, reason):
    return Move(k.name, *clamp_place(x, y, k.spell), reason)


def _side(x):
    return LEFT_X if x < CENTER_X else RIGHT_X


def _defender_score(k, threat):
    b = _k(threat.name)
    if k.spell:
        return -1
    if threat.air and not k.hits_air:
        return -1
    points = 3
    if b.targets_buildings and k.building:
        points += 6
    elif b.tank or b.targets_buildings:
        points += k.dps / 40 + (4 if k.name in ANTI_TANK else 0) + (2 if k.swarm and not threat.air else 0)
    elif b.swarm:
        points += (5 if k.splash else 0) + k.hp / 400
    else:
        points += k.dps / 50 + k.hp / 500
    if k.targets_buildings:
        return -1
    if b.splash and b.reach < 2 and k.swarm:
        points -= 5
    if k.building and b.reach >= 4 and not b.targets_buildings:
        return -1
    return points - k.cost * 0.5


def defend(state):
    foes = sorted((e for e in _enemies(state) if e.y >= WARNING_Y), key=lambda e: -e.y)
    if not foes:
        return None
    cards = _playable(state)
    front = foes[0]
    group = _group(foes, front)
    spell = [k for k in cards if k.spell and k.splash >= 2 and k.cost <= 4]
    spell = [z for z in spell if _spell_value(z, group) >= z.cost]
    if len(group) >= 3 and spell and any(_k(e.name).swarm for e in group):
        z = min(spell, key=lambda k: k.cost)
        return _move(z, *_lead(front, 0.5), f"{z.name} on swarm")
    threat = max(foes[:4], key=lambda e: _k(e.name).cost)
    b = _k(threat.name)
    rated = sorted(((_defender_score(k, threat), k) for k in cards), key=lambda t: -t[0])
    if not rated or rated[0][0] <= 0:
        return None
    k = rated[0][1]
    if k.building:
        return _move(k, *building_spot(threat.x, threat.y), f"{k.name} pulls {b.name}")
    if k.ranged:
        x = (CENTER_X - 3.0 if threat.x < CENTER_X else CENTER_X + 3.0) if k.name == "Witch" else (CENTER_X - 2.5 if threat.x < CENTER_X else CENTER_X + 2.5)
        y = 26.0 if k.name == "Witch" else min(max(threat.y + 3.0, 21.5), 23.5)
        return _move(k, x, y, f"{k.name} shoots {b.name} from the middle")
    x = threat.x + (CENTER_X - threat.x) * 0.4
    return _move(k, x, max(threat.y + 2.5, 18.5), f"{k.name} vs {b.name}")


def _spell_value(z, group):
    count = {}
    for e in group:
        count[e.name] = count.get(e.name, 0) + 1
    worth = 0
    for n, c in count.items():
        k = _k(n)
        share = min(1, z.damage / max(k.hp, 1))
        worth += k.cost * min(c / max(k.count, 1), 1) * share
    return worth


def cast_spells(state):
    foes = [e for e in _enemies(state) if e.y < BRIDGE_Y + 2]
    cards = [k for k in _playable(state) if k.spell and k.splash >= 2]
    for z in sorted(cards, key=lambda k: -k.cost):
        for e in foes:
            group = _group(foes, e, z.splash)
            if len(group) >= 2 and _spell_value(z, group) >= z.cost + 1:
                return _move(z, *_lead(e, 0.9), f"{z.name} on {len(group)} units")
    return None


def attack(state):
    cards = _playable(state)
    own_units = [e for e in state.units if e.own and _k(e.name)]
    wincon = next((e for e in own_units if _k(e.name).targets_buildings), None)
    side = LEFT_X if state.tower_hp_left <= state.tower_hp_right else RIGHT_X
    if wincon:
        supporters = sorted((k for k in cards if not k.spell and not k.building and not k.targets_buildings), key=lambda k: -k.dps)
        if supporters and state.elixir >= supporters[0].cost + 1:
            k = supporters[0]
            return _move(k, wincon.x, min(wincon.y + (3 if k.ranged else 1.5), 30.0), f"{k.name} behind {wincon.name}")
        return None
    for k in sorted((k for k in cards if k.targets_buildings), key=lambda k: -k.cost):
        b = evaluate(state.elixir, state.enemy, k.name, 6 if k.speed >= 90 else 9)
        if b.push_now or state.elixir >= PUSH_READY:
            y = 17.5 if k.speed >= 60 or state.elixir < 9.8 else 29.5
            return _move(k, side, y, f"{k.name}-Push: {b.reason}")
    if state.elixir >= PUSH_READY:
        cheap = sorted((k for k in cards if not k.spell), key=lambda k: k.cost)
        if cheap:
            k = cheap[0]
            return _move(k, CENTER_X - 2.5 if side == LEFT_X else CENTER_X + 2.5, 30.5, f"Elixir full, {k.name} in the back to cycle")
    return None


def decide(state):
    for rule in (defend, cast_spells, attack):
        if move := rule(state):
            return move
    return None
