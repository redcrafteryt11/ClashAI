from crki.gehirn.regeln import Zug, platz
from crki.deck import NAME
from crki.karten import alle

MITTE_X = 9.0
REAKTION = 1.0
ALLEIN = 5.0
KITE = {"Valkyrie", "Knight", "MiniPekka", "DarkPrince", "Prince", "Fisherman"}
GEBAEUDE_ZIEL = {"HogRider", "RamRider", "BattleRam", "Giant", "RoyalHogs", "RoyalGiant", "ElectroGiant", "Golem"}
BODEN_SCHWARM = {"Goblins", "GoblinGang", "SkeletonArmy", "SpearGoblins", "Wallbreakers"}
LUFT_KLEIN = {"Bats"}
LUFT_SCHWARM = {"Bats", "Minions", "MinionHorde", "SkeletonDragons"}


def _mitte(x):
    return MITTE_X - 0.5 if x < MITTE_X else MITTE_X + 0.5


def _kite(s):
    x, y = s.bald(REAKTION)
    if not 15.5 <= y <= 21.5:
        return None
    return _mitte(x), max(y + 1.0, 18.5)


def _kanone(s):
    x, y = s.bald(REAKTION)
    start = 9.0 if _tempo(s) >= 2 else 13.0
    if not start <= s.einheit.y <= 20.0:
        return None
    return _mitte(x), 21.0


def _drauf(s):
    x, y = s.bald(REAKTION)
    if y < 17.0:
        return None
    return x, y


def _log(s):
    x, y = s.bald(0.6)
    if y < 15.0:
        return None
    return x, min(y + 1.5, 31.0)


def _zauber(s):
    x, y = s.bald(0.8)
    if y < 13.0:
        return None
    return x, y


def _tempo(s):
    k = alle().get(s.einheit.name)
    return (k.tempo if k and k.tempo else 60) / 60


ALLE_PLAENE = {
    "hog26": (
        (KITE, (("IceGolemite", _kite), ("Skeletons", _drauf))),
        (GEBAEUDE_ZIEL, (("Cannon", _kanone), ("Skeletons", _drauf), ("IceSpirits", _drauf))),
        (BODEN_SCHWARM, (("Log", _log),)),
        (LUFT_KLEIN, (("IceSpirits", _drauf),)),
    ),
    "giant_gy": (
        ({"Valkyrie"}, (("Tesla", _kanone),)),
        (KITE - {"Valkyrie"}, (("SkeletonWarriors", _drauf), ("Tesla", _kanone))),
        (GEBAEUDE_ZIEL, (("Tesla", _kanone), ("SkeletonWarriors", _drauf))),
        (BODEN_SCHWARM, (("Snowball", _zauber), ("Arrows", _zauber))),
        (LUFT_SCHWARM, (("Arrows", _zauber),)),
    ),
}
PLAENE = ALLE_PLAENE[NAME]


def _allein(s, spuren):
    return all(o is s or o.einheit.y < 10 or abs(o.einheit.x - s.einheit.x) + abs(o.einheit.y - s.einheit.y) > ALLEIN for o in spuren)


def _bereit(lage, name):
    return name in lage.hand and name in alle() and alle()[name].kosten <= lage.elixier


def konter_zug(lage, spuren, beantwortet):
    for s in sorted(spuren, key=lambda s: -s.einheit.y):
        name = s.einheit.name
        if s.id in beantwortet or not _allein(s, spuren):
            continue
        for gruppe, optionen in PLAENE:
            if name not in gruppe:
                continue
            for karte, ort in optionen:
                if not _bereit(lage, karte) or not (p := ort(s)):
                    continue
                beantwortet.add(s.id)
                return Zug(karte, *platz(*p, alle()[karte].zauber), f"Konter: {karte} gegen {name}")
    return None
