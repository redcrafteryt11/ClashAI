import re
from crki.karten import alle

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


def zu_karte(schluessel):
    form = "evo" if schluessel.endswith("-ev1") else "hero" if schluessel.endswith("-hero") else ""
    basis = schluessel.removesuffix("-ev1").removesuffix("-hero")
    kebab = {re.sub(r"(?<!^)(?=[A-Z])", "-", n).lower(): n for n in alle()}
    return EXTRA.get(basis) or kebab.get(basis), form
