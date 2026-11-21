import re
from crki.cards import all_cards

EXTRA = {
    "archers": "Archer", "bandit": "Assassin", "barbarian-barrel": "BarbLog", "cannon-cart": "MovingCannon",
    "dart-goblin": "BlowdartGoblin", "elite-barbarians": "AngryBarbarians", "elixir-collector": "Elixir Collector",
    "executioner": "AxeMan", "fire-spirit": "FireSpirits", "flying-machine": "DartBarrell", "furnace": "FirespiritHut",
    "giant-snowball": "Snowball", "guards": "SkeletonWarriors", "heal-spirit": "Heal", "ice-golem": "IceGolemite",
    "ice-spirit": "IceSpirits", "lumberjack": "RageBarbarian", "magic-archer": "EliteArcher", "mother-witch": "WitchMother",
    "night-witch": "DarkWitch", "royal-ghost": "Ghost", "skeleton-barrel": "SkeletonBalloon", "sparky": "ZapMachine",
    "the-log": "Log", "void": "DarkMagic", "wall-breakers": "Wallbreakers", "x-bow": "Xbow", "zappies": "MiniSparkys",
    "party-rocket": "GoblinPartyRocket", "party-hut": "GoblinPartyHut",
}


def to_card(keyname):
    form = "evo" if keyname.endswith("-ev1") else "hero" if keyname.endswith("-hero") else ""
    basis = keyname.removesuffix("-ev1").removesuffix("-hero")
    kebab = {re.sub(r"(?<!^)(?=[A-Z])", "-", n).lower(): n for n in all_cards()}
    return EXTRA.get(basis) or kebab.get(basis), form


DISPLAY = {v: k.replace("-", " ").title().replace(" ", "") for k, v in EXTRA.items()}


def readable(text):
    return re.sub(r"[A-Za-z]+", lambda m: DISPLAY.get(m.group(0), m.group(0)), text)
