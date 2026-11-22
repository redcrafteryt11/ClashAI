from crki.brain.rules import GRAVEYARD_LEFT, GRAVEYARD_RIGHT, Move, clamp_place
import time
from crki.deck import NAME
from crki.cards import all_cards
from crki.timings import time_to_effect
from crki.brain.general import building_spot, before_tower

CENTER_X = 9.0
REACTION = 1.0
ALONE = 5.0
KITE = {"Valkyrie", "Knight", "MiniPekka", "DarkPrince", "Prince", "Fisherman"}
BUILDING_TARGETERS = {"HogRider", "RamRider", "BattleRam", "Giant", "RoyalHogs", "RoyalGiant", "ElectroGiant", "Golem"}
GROUND_SWARM = {"Goblins", "GoblinGang", "SkeletonArmy", "SpearGoblins", "Wallbreakers"}
AIR_SMALL = {"Bats"}
AIR_SWARM = {"Bats", "Minions", "MinionHorde", "SkeletonDragons"}
AIR_TANK = {"Balloon", "LavaHound"}
AIR_SPLASH = {"BabyDragon", "ElectroDragon", "InfernoDragon", "MegaMinion", "Phoenix"}
SPLASH = {n for n, k in all_cards().items() if k.splash and k.reach < 2 and not k.spell and not k.building}
RANGED = {"Wizard", "Musketeer", "Hunter", "AxeMan", "EliteArcher", "BlowdartGoblin", "Firecracker", "IceWizard", "ElectroWizard", "Witch", "Princess", "Archer", "Bowler"}
HEAVY_GROUND = {"Pekka", "AngryBarbarians", "Barbarians", "RoyalRecruits", "GiantSkeleton"}
ARROW_TARGETS = {"Princess", "BlowdartGoblin", "Firecracker", "Archer", "SpearGoblins", "Minions"}


def _center(x):
    return CENTER_X - 0.5 if x < CENTER_X else CENTER_X + 0.5


def _kite(s, t):
    x, y = s.soon(t)
    if not 15.5 <= y <= 21.5:
        return None
    return _center(x), max(y + 1.0, 18.5)


def _building_spot(s, t):
    x, y = s.soon(t)
    start = 10.0 if _speed(s) >= 1.5 else 15.0
    if not start <= s.unit.y <= 22.0:
        return None
    return building_spot(x, y)


def _on_top(s, t):
    x, y = s.soon(t)
    if y < 17.0:
        return None
    return x, y


def _log(s, t):
    x, y = s.soon(t)
    if y < 15.0:
        return None
    return x, min(y + 1.5, 31.0)


def _spell(s, t):
    if not s.confident(t):
        return None
    x, y = s.soon(t)
    if y < 13.0:
        return None
    return x, before_tower(x, y, s.unit.y)


def _behind_tower(s, t):
    x, y = s.soon(t)
    if y < 12.0:
        return None
    return (CENTER_X - 3.0 if x < CENTER_X else CENTER_X + 3.0), 26.0


def _bowler(s, t):
    x, y = s.soon(t)
    if y < 14.0:
        return None
    return CENTER_X + (-2.5 if x < CENTER_X else 2.5), min(max(y + 3.0, 21.5), 23.5)


def _on_top_safe(s, t):
    if s.unit.name in SPLASH:
        return None
    return _on_top(s, t)


def _speed(s):
    k = all_cards().get(s.unit.name)
    return (k.speed if k and k.speed else 60) / 60


ALL_PLANS = {
    "hog26": (
        (KITE, (("IceGolemite", _kite), ("Skeletons", _on_top))),
        (BUILDING_TARGETERS, (("Cannon", _building_spot), ("Skeletons", _on_top), ("IceSpirits", _on_top))),
        (GROUND_SWARM, (("Log", _log),)),
        (AIR_SMALL, (("IceSpirits", _on_top),)),
    ),
    "giant_gy": (
        ({"Valkyrie", "DarkPrince", "SkeletonKing", "MegaKnight", "Bowler"}, (("Tesla", _building_spot), ("Witch", _behind_tower))),
        (HEAVY_GROUND, (("Bowler", _bowler), ("Tesla", _building_spot), ("SkeletonWarriors", _on_top_safe))),
        (KITE - {"Valkyrie", "DarkPrince"}, (("SkeletonWarriors", _on_top_safe), ("Tesla", _building_spot))),
        (RANGED - {"Bowler"}, (("SkeletonWarriors", _on_top), ("Witch", _behind_tower))),
        (BUILDING_TARGETERS - AIR_TANK, (("Tesla", _building_spot), ("SkeletonWarriors", _on_top))),
        (AIR_TANK, (("Tesla", _building_spot), ("Witch", _behind_tower))),
        (AIR_SPLASH, (("Witch", _behind_tower), ("Tesla", _building_spot))),
        (GROUND_SWARM, (("Snowball", _spell), ("Arrows", _spell))),
        (AIR_SWARM, (("Arrows", _spell), ("Witch", _behind_tower))),
    ),
}
PLANS = ALL_PLANS[NAME]


def _alone(s, tracks):
    return all(o is s or o.unit.y < 10 or abs(o.unit.x - s.unit.x) + abs(o.unit.y - s.unit.y) > ALONE for o in tracks)


def _ready(state, name):
    return name in state.hand and name in all_cards() and all_cards()[name].cost <= state.elixir


AMBUSH_PAUSE = 6.0
AMBUSH = {
    "GoblinBarrel": ("Arrows", "Snowball", "Log", "Fireball"),
    "GoblinDrill": ("SkeletonWarriors", "Skeletons", "Log"),
    "Miner": ("SkeletonWarriors", "Skeletons", "IceSpirits"),
}
_last = {}


SIEGE = {"Mortar", "Xbow"}
AGAINST_SIEGE = ("Giant", "SkeletonWarriors", "Witch", "Knight", "MiniPekka", "HogRider", "Musketeer")


def siege(state, raw):
    now = time.time()
    for e in raw:
        if e.own or e.name not in SIEGE or not 6.0 <= e.y <= 15.5 or now - _last.get(e.name, 0) < 10.0:
            continue
        x = 3.5 if e.x < CENTER_X else 14.5
        for card in AGAINST_SIEGE:
            if _ready(state, card):
                _last[e.name] = now
                return Move(card, *clamp_place(x, 17.5), f"Siege: {card} vs {e.name}")
    return None


def arrows(state, raw, tracks):
    now = time.time()
    if not _ready(state, "Arrows"):
        return None
    t = time_to_effect("Arrows")
    for s in tracks:
        e = s.unit
        if e.name not in ARROW_TARGETS or not 3.0 <= e.y <= 17.0 or not s.confident(t) or now - _last.get("arrow_" + e.name, 0) < 10.0:
            continue
        if any(not r.own and r.name not in ARROW_TARGETS and abs(r.x - e.x) < 1.2 and abs(r.y - e.y) < 1.2 for r in raw):
            continue
        if e.name == "Minions" and sum(o.unit.name == "Minions" and abs(o.unit.x - e.x) < 2.5 and abs(o.unit.y - e.y) < 2.5 for o in tracks) < 2:
            continue
        _last["arrow_" + e.name] = now
        return Move("Arrows", *clamp_place(*s.soon(t), True), f"Arrows on {e.name}", s.id)
    return None


def ambush(state, raw):
    now = time.time()
    for e in raw:
        if e.own or e.name not in AMBUSH or now - _last.get(e.name, 0) < AMBUSH_PAUSE:
            continue
        if e.name == "GoblinBarrel":
            goal = (3.5 if e.x < CENTER_X else 14.5, 22.0)
        elif e.y >= 16.5:
            goal = (e.x, e.y)
        else:
            continue
        for card in AMBUSH[e.name]:
            if _ready(state, card):
                _last[e.name] = now
                return Move(card, *clamp_place(*goal, all_cards()[card].spell), f"Ambush: {card} vs {e.name}")
    return None


def counter_move(state, tracks, answered, raw=()):
    if move := ambush(state, raw) or siege(state, raw) or (NAME == "giant_gy" and arrows(state, raw, tracks)):
        return move
    move = _defend(state, tracks, answered)
    return move or graveyard(state)


_giant = {}


def giant_placed(x, y):
    _giant.update(x=x, y=y, t=time.time())


def _giant_at_tower(state):
    giant_unit = next((e for e in state.units if e.own and e.name == "Giant" and 6.0 <= e.y <= 10.5), None)
    if not _giant or time.time() - _giant["t"] > 35.0:
        return None
    if giant_unit:
        return giant_unit.x
    elapsed = time.time() - _giant["t"]
    arrival = max(_giant["y"] - 10.0, 0.0) / 0.75 + 1.0
    if arrival <= elapsed <= arrival + 8.0:
        return _giant["x"]
    return None


def graveyard_reserved(state):
    if NAME != "giant_gy" or "Graveyard" not in state.hand or not _giant:
        return False
    return time.time() - _giant["t"] <= max(_giant["y"] - 10.0, 0.0) / 0.75 + 9.0


def graveyard(state):
    if NAME != "giant_gy" or not _ready(state, "Graveyard") or time.time() - _last.get("Graveyard", 0) < 8.0:
        return None
    x = _giant_at_tower(state)
    if x is None:
        return None
    _last["Graveyard"] = time.time()
    left = x < CENTER_X
    stands = state.tower_hp_left if left else state.tower_hp_right
    if stands:
        return Move("Graveyard", *clamp_place(*(GRAVEYARD_LEFT if left else GRAVEYARD_RIGHT), True), "Graveyard on the tower")
    return Move("Graveyard", *clamp_place(CENTER_X, 2.0, True), "Graveyard on the king")


def _defend(state, tracks, answered):
    for s in sorted(tracks, key=lambda s: -s.unit.y):
        name = s.unit.name
        if s.id in answered:
            continue
        for group, options in PLANS:
            if name not in group:
                continue
            for card, pos in options:
                if not _ready(state, card) or not (p := pos(s, time_to_effect(card, s.unit.x, s.unit.y))):
                    continue
                answered.add(s.id, time_to_effect(card) + 1.0)
                return Move(card, *clamp_place(*p, all_cards()[card].spell), f"Counter: {card} vs {name}", s.id)
    return None
