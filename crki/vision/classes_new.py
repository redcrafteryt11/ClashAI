from crki.vision.classes import CLASSES

NEW = ("barbarian_launcher", "berserker", "boss_bandit", "goblin_demolisher", "goblin_giant", "goblin_machine", "goblinstein", "minion_giant", "party_hut", "party_rocket", "raging_prince", "ronin", "rune_giant", "santa_hog_rider", "skeleton_barrel", "spirit_empress", "super_archers", "super_hog_rider", "super_ice_golem", "super_knight", "super_lava_hound", "super_magic_archer", "super_mini_pekka", "super_witch", "suspicious_bush", "terry", "vines")
NEW_FLYING = {"super_lava_hound", "skeleton_barrel", "minion_giant"}
SPELLS = ("fireball", "arrows", "zap", "the_log", "poison", "rocket", "lightning", "tornado", "freeze", "earthquake", "rage", "goblin_barrel", "graveyard", "barbarian_barrel", "royal_delivery", "giant_snowball_spell", "void", "goblin_curse", "clone", "mirror_effect")
SPLIT = ("goblinstein_monster", "goblinstein_doctor")
NAMES = tuple(dict.fromkeys([k[0] for k in CLASSES] + list(SPELLS) + list(NEW) + list(SPLIT)))

SPELLS_RF = {"fireball": "Fireball", "arrows": "Arrows", "zap": "Zap", "the_log": "Log", "poison": "Poison", "rocket": "Rocket", "lightning": "Lightning", "tornado": "Tornado", "freeze": "Freeze", "earthquake": "Earthquake", "rage": "Rage", "goblin_barrel": "GoblinBarrel", "graveyard": "Graveyard", "barbarian_barrel": "BarbLog", "royal_delivery": "RoyalDelivery", "giant_snowball_spell": "Snowball", "void": "DarkMagic", "goblin_curse": "GoblinCurse", "clone": "Clone", "mirror_effect": "Mirror"}
RAW_INFO = {raw: (rf, air) for raw, rf, air in CLASSES} | {z: (rf, False) for z, rf in SPELLS_RF.items()}


def _new_name(raw):
    from crki.vision.card_names import to_card
    return to_card(raw.replace("_", "-"))[0] or "".join(t.title() for t in raw.split("_"))


RAW_INFO |= {n: (_new_name(n), n in NEW_FLYING) for n in NEW}
RAW_INFO |= {n: (RAW_INFO["goblinstein"][0], False) for n in SPLIT}
