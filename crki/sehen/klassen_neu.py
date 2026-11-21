from crki.sehen.klassen import KLASSEN

NEU = ("barbarian_launcher", "berserker", "boss_bandit", "goblin_demolisher", "goblin_giant", "goblin_machine", "goblinstein", "minion_giant", "party_hut", "party_rocket", "raging_prince", "ronin", "rune_giant", "santa_hog_rider", "skeleton_barrel", "spirit_empress", "super_archers", "super_hog_rider", "super_ice_golem", "super_knight", "super_lava_hound", "super_magic_archer", "super_mini_pekka", "super_witch", "suspicious_bush", "terry", "vines")
NEU_FLIEGT = {"super_lava_hound", "skeleton_barrel", "minion_giant"}
ZAUBER = ("fireball", "arrows", "zap", "the_log", "poison", "rocket", "lightning", "tornado", "freeze", "earthquake", "rage", "goblin_barrel", "graveyard", "barbarian_barrel", "royal_delivery", "giant_snowball_spell", "void", "goblin_curse", "clone", "mirror_effect")
NAMEN = tuple(dict.fromkeys([k[0] for k in KLASSEN] + list(ZAUBER) + list(NEU)))

ZAUBER_RF = {"fireball": "Fireball", "arrows": "Arrows", "zap": "Zap", "the_log": "Log", "poison": "Poison", "rocket": "Rocket", "lightning": "Lightning", "tornado": "Tornado", "freeze": "Freeze", "earthquake": "Earthquake", "rage": "Rage", "goblin_barrel": "GoblinBarrel", "graveyard": "Graveyard", "barbarian_barrel": "BarbLog", "royal_delivery": "RoyalDelivery", "giant_snowball_spell": "Snowball", "void": "DarkMagic", "goblin_curse": "GoblinCurse", "clone": "Clone", "mirror_effect": "Mirror"}
ROH_INFO = {roh: (rf, luft) for roh, rf, luft in KLASSEN} | {z: (rf, False) for z, rf in ZAUBER_RF.items()}


def _neu_name(roh):
    from crki.sehen.kartennamen import zu_karte
    return zu_karte(roh.replace("_", "-"))[0] or "".join(t.title() for t in roh.split("_"))


ROH_INFO |= {n: (_neu_name(n), n in NEU_FLIEGT) for n in NEU}
