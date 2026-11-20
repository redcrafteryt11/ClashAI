from crki.sehen.klassen import KLASSEN

ZAUBER = ("fireball", "arrows", "zap", "the_log", "poison", "rocket", "lightning", "tornado", "freeze", "earthquake", "rage", "goblin_barrel", "graveyard", "barbarian_barrel", "royal_delivery", "giant_snowball_spell", "void", "goblin_curse", "clone", "mirror_effect")
NAMEN = tuple(dict.fromkeys([k[0] for k in KLASSEN] + list(ZAUBER)))

ZAUBER_RF = {"fireball": "Fireball", "arrows": "Arrows", "zap": "Zap", "the_log": "Log", "poison": "Poison", "rocket": "Rocket", "lightning": "Lightning", "tornado": "Tornado", "freeze": "Freeze", "earthquake": "Earthquake", "rage": "Rage", "goblin_barrel": "GoblinBarrel", "graveyard": "Graveyard", "barbarian_barrel": "BarbLog", "royal_delivery": "RoyalDelivery", "giant_snowball_spell": "Snowball", "void": "DarkMagic", "goblin_curse": "GoblinCurse", "clone": "Clone", "mirror_effect": "Mirror"}
ROH_INFO = {roh: (rf, luft) for roh, rf, luft in KLASSEN} | {z: (rf, False) for z, rf in ZAUBER_RF.items()}
