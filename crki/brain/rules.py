from dataclasses import dataclass, field
from crki.cards import all_cards, card
from crki.brain.push import evaluate

BRIDGE_Y = 16
WARNING_Y = 13
LEFT_X, RIGHT_X = 3, 14
TANKS = {"Giant", "Golem", "HogRider", "Pekka", "RoyalGiant", "GoblinGiant", "ElectroGiant", "BattleRam", "RamRider", "Balloon", "LavaHound", "MegaKnight", "ElixirGolem", "GiantSkeleton"}
SWARM = {"Skeletons", "SkeletonArmy", "Goblins", "SpearGoblins", "GoblinGang", "Minions", "MinionHorde", "Bats", "Barbarians", "Guards", "FireSpirits", "IceSpirits", "Wallbreakers", "Rascals", "RoyalRecruits"}
VALUABLE = {"Musketeer", "Wizard", "Witch", "Princess", "ElectroWizard", "IceWizard", "MagicArcher", "Executioner", "BabyDragon", "Firecracker", "Hunter", "Sparky", "ThreeMusketeers", "DartGoblin", "Bowler"}
AGAINST_AIR = ("Musketeer", "Minions", "Archer")
AGAINST_TANK = ("MiniPekka", "Knight", "Minions")
AGAINST_GROUND = ("Knight", "MiniPekka", "Archer", "Musketeer")


@dataclass(frozen=True)
class Unit:
    name: str
    x: float
    y: float
    air: bool = False
    own: bool = False
    raw: str = ""

    @property
    def spell(self):
        return self.name in all_cards() and card(self.name).kind == "spell"


@dataclass
class State:
    elixir: float
    hand: list
    enemy: object
    units: list = field(default_factory=list)
    tower_hp_left: int = 1
    tower_hp_right: int = 1
    own_hp: tuple = (1.0, 1.0)


@dataclass(frozen=True)
class Move:
    card: str
    x: float
    y: float
    reason: str
    goal: int = -1


GRAVEYARD_LEFT, GRAVEYARD_RIGHT = (2.0, 9.5), (16.0, 9.5)
TOWERS = ((1.5, 21.0, 5.5, 25.0), (12.5, 21.0, 16.5, 25.0), (6.5, 25.0, 11.5, 31.0))


def clamp_place(x, y, spell=False):
    x = min(max(x, 0.5), 17.5)
    if spell:
        return x, min(max(y, 0.5), 31.5)
    y = min(max(y, 17.5), 30.5)
    for x0, y0, x1, y1 in TOWERS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            y = y0 - 0.5
    return x, y


def _move(k, x, y, reason):
    return Move(k, *clamp_place(x, y, card(k).kind == "spell"), reason)


def _building(e):
    return e.name in all_cards() and card(e.name).kind == "building" and e.y < BRIDGE_Y


def _playable(state, candidates):
    for k in candidates:
        if k in state.hand and card(k).cost <= state.elixir:
            return k
    return None


def _weaker_side(state):
    return LEFT_X if state.tower_hp_left <= state.tower_hp_right else RIGHT_X


def defend(state):
    attacker = sorted((e for e in state.units if not e.own and not e.spell and not _building(e) and e.y >= WARNING_Y), key=lambda e: -e.y)
    if not attacker:
        return None
    group = [e for e in attacker if abs(e.x - attacker[0].x) < 3 and abs(e.y - attacker[0].y) < 3]
    if sum(e.name in SWARM for e in group) >= 3 and (k := _playable(state, ("Arrows",))):
        z = attacker[0]
        return _move(k, z.x, z.y, "swarm on our side")
    goal = next((e for e in attacker if e.name in TANKS), attacker[0])
    candidates = AGAINST_AIR if goal.air else AGAINST_TANK if goal.name in TANKS else AGAINST_GROUND
    k = _playable(state, candidates)
    if not k:
        return None
    x = 8.5 + (goal.x - 8.5) * 0.5
    return _move(k, x, min(goal.y + 2.5, 26.5), f"defense vs {goal.name}")


def cast_spells(state):
    foe = [e for e in state.units if not e.own and not e.spell and e.y < BRIDGE_Y]
    for z in foe:
        close = [e for e in foe if abs(e.x - z.x) < 2.5 and abs(e.y - z.y) < 2.5]
        worth = sum(card(e.name).cost for e in close if e.name in all_cards())
        if worth >= 6 and any(e.name in VALUABLE for e in close) and (k := _playable(state, ("Fireball",))):
            return _move(k, z.x, z.y, "fireball on valuable group")
    return None


def attack(state):
    own_giant = any(e.own and e.name == "Giant" for e in state.units)
    x = _weaker_side(state)
    if "Giant" in state.hand and not own_giant:
        b = evaluate(state.elixir, state.enemy, "Giant", 8)
        if b.push_now or state.elixir >= 9.5:
            return _move("Giant", x, 17.5, f"Giant-Push: {b.reason}")
    giant_unit = next((e for e in state.units if e.own and e.name == "Giant"), None)
    if giant_unit and (k := _playable(state, ("Musketeer", "Archer", "Minions"))):
        return _move(k, giant_unit.x, giant_unit.y + 2.5, "support behind the giant")
    if state.elixir >= 9.5 and (k := _playable(state, ("Musketeer", "Archer", "Knight"))):
        return _move(k, x, 20.5, "elixir full, support in front of the tower")
    return None


def decide(state):
    for rule in (defend, cast_spells, attack):
        if move := rule(state):
            return move
    return None
