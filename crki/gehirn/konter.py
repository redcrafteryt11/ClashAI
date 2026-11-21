from crki.gehirn.regeln import Zug, platz
import time
from crki.deck import NAME
from crki.karten import alle
from crki.zeiten import bis_wirkung
from crki.gehirn.allgemein import gebaeude_ort, vor_turm

MITTE_X = 9.0
REAKTION = 1.0
ALLEIN = 5.0
KITE = {"Valkyrie", "Knight", "MiniPekka", "DarkPrince", "Prince", "Fisherman"}
GEBAEUDE_ZIEL = {"HogRider", "RamRider", "BattleRam", "Giant", "RoyalHogs", "RoyalGiant", "ElectroGiant", "Golem"}
BODEN_SCHWARM = {"Goblins", "GoblinGang", "SkeletonArmy", "SpearGoblins", "Wallbreakers"}
LUFT_KLEIN = {"Bats"}
LUFT_SCHWARM = {"Bats", "Minions", "MinionHorde", "SkeletonDragons"}
LUFT_TANK = {"Balloon", "LavaHound"}
LUFT_FLAECHE = {"BabyDragon", "ElectroDragon", "InfernoDragon", "MegaMinion", "Phoenix"}
FLAECHE = {n for n, k in alle().items() if k.flaeche and k.reichweite < 2 and not k.zauber and not k.gebaeude}
FERNKAEMPFER = {"Wizard", "Musketeer", "Hunter", "AxeMan", "EliteArcher", "BlowdartGoblin", "Firecracker", "IceWizard", "ElectroWizard", "Witch", "Princess", "Archer", "Bowler"}
PFEIL_ZIELE = {"Princess", "BlowdartGoblin", "Firecracker", "Archer", "SpearGoblins", "Minions"}


def _mitte(x):
    return MITTE_X - 0.5 if x < MITTE_X else MITTE_X + 0.5


def _kite(s, t):
    x, y = s.bald(t)
    if not 15.5 <= y <= 21.5:
        return None
    return _mitte(x), max(y + 1.0, 18.5)


def _kanone(s, t):
    x, y = s.bald(t)
    start = 10.0 if _tempo(s) >= 1.5 else 15.0
    if not start <= s.einheit.y <= 22.0:
        return None
    return gebaeude_ort(x, y)


def _drauf(s, t):
    x, y = s.bald(t)
    if y < 17.0:
        return None
    return x, y


def _log(s, t):
    x, y = s.bald(t)
    if y < 15.0:
        return None
    return x, min(y + 1.5, 31.0)


def _zauber(s, t):
    if not s.sicher(t):
        return None
    x, y = s.bald(t)
    if y < 13.0:
        return None
    return x, vor_turm(x, y, s.einheit.y)


def _hinter_turm(s, t):
    x, y = s.bald(t)
    if y < 12.0:
        return None
    return (MITTE_X - 3.0 if x < MITTE_X else MITTE_X + 3.0), 26.0


def _drauf_sicher(s, t):
    if s.einheit.name in FLAECHE:
        return None
    return _drauf(s, t)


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
        ({"Valkyrie", "DarkPrince", "SkeletonKing", "MegaKnight", "Bowler"}, (("Tesla", _kanone), ("Witch", _hinter_turm))),
        (KITE - {"Valkyrie", "DarkPrince"}, (("SkeletonWarriors", _drauf_sicher), ("Tesla", _kanone))),
        (FERNKAEMPFER - {"Bowler"}, (("SkeletonWarriors", _drauf), ("Witch", _hinter_turm))),
        (GEBAEUDE_ZIEL - LUFT_TANK, (("Tesla", _kanone), ("SkeletonWarriors", _drauf))),
        (LUFT_TANK, (("Tesla", _kanone), ("Witch", _hinter_turm))),
        (LUFT_FLAECHE, (("Witch", _hinter_turm), ("Tesla", _kanone))),
        (BODEN_SCHWARM, (("Snowball", _zauber), ("Arrows", _zauber))),
        (LUFT_SCHWARM, (("Arrows", _zauber), ("Witch", _hinter_turm))),
    ),
}
PLAENE = ALLE_PLAENE[NAME]


def _allein(s, spuren):
    return all(o is s or o.einheit.y < 10 or abs(o.einheit.x - s.einheit.x) + abs(o.einheit.y - s.einheit.y) > ALLEIN for o in spuren)


def _bereit(lage, name):
    return name in lage.hand and name in alle() and alle()[name].kosten <= lage.elixier


UEBERFALL_PAUSE = 6.0
UEBERFALL = {
    "GoblinBarrel": ("Arrows", "Snowball", "Log", "Fireball"),
    "GoblinDrill": ("SkeletonWarriors", "Skeletons", "Log"),
    "Miner": ("SkeletonWarriors", "Skeletons", "IceSpirits"),
}
_zuletzt = {}


BELAGERUNG = {"Mortar", "Xbow"}
GEGEN_BELAGERUNG = ("Giant", "SkeletonWarriors", "Witch", "Knight", "MiniPekka", "HogRider", "Musketeer")


def belagerung(lage, roh):
    jetzt = time.time()
    for e in roh:
        if e.eigen or e.name not in BELAGERUNG or not 6.0 <= e.y <= 15.5 or jetzt - _zuletzt.get(e.name, 0) < 10.0:
            continue
        x = 3.5 if e.x < MITTE_X else 14.5
        for karte in GEGEN_BELAGERUNG:
            if _bereit(lage, karte):
                _zuletzt[e.name] = jetzt
                return Zug(karte, *platz(x, 17.5), f"Belagerung: {karte} gegen {e.name}")
    return None


def pfeile(lage, roh, spuren):
    jetzt = time.time()
    if not _bereit(lage, "Arrows"):
        return None
    t = bis_wirkung("Arrows")
    for s in spuren:
        e = s.einheit
        if e.name not in PFEIL_ZIELE or not 3.0 <= e.y <= 17.0 or not s.sicher(t) or jetzt - _zuletzt.get("pfeil_" + e.name, 0) < 10.0:
            continue
        if any(not r.eigen and r.name not in PFEIL_ZIELE and abs(r.x - e.x) < 1.2 and abs(r.y - e.y) < 1.2 for r in roh):
            continue
        if e.name == "Minions" and sum(o.einheit.name == "Minions" and abs(o.einheit.x - e.x) < 2.5 and abs(o.einheit.y - e.y) < 2.5 for o in spuren) < 2:
            continue
        _zuletzt["pfeil_" + e.name] = jetzt
        return Zug("Arrows", *platz(*s.bald(t), True), f"Pfeile auf {e.name}", s.id)
    return None


def ueberfall(lage, roh):
    jetzt = time.time()
    for e in roh:
        if e.eigen or e.name not in UEBERFALL or jetzt - _zuletzt.get(e.name, 0) < UEBERFALL_PAUSE:
            continue
        if e.name == "GoblinBarrel":
            ziel = (3.5 if e.x < MITTE_X else 14.5, 22.0)
        elif e.y >= 16.5:
            ziel = (e.x, e.y)
        else:
            continue
        for karte in UEBERFALL[e.name]:
            if _bereit(lage, karte):
                _zuletzt[e.name] = jetzt
                return Zug(karte, *platz(*ziel, alle()[karte].zauber), f"Überfall: {karte} gegen {e.name}")
    return None


def konter_zug(lage, spuren, beantwortet, roh=()):
    if zug := ueberfall(lage, roh) or belagerung(lage, roh) or (NAME == "giant_gy" and pfeile(lage, roh, spuren)):
        return zug
    zug = _verteidigen(lage, spuren, beantwortet)
    return zug or friedhof(lage)


_giant = {}


def giant_gelegt(x, y):
    _giant.update(x=x, y=y, t=time.time())


def _giant_am_turm(lage):
    riese = next((e for e in lage.einheiten if e.eigen and e.name == "Giant" and 6.0 <= e.y <= 10.5), None)
    if not _giant or time.time() - _giant["t"] > 35.0:
        return None
    if riese:
        return riese.x
    vergangen = time.time() - _giant["t"]
    ankunft = max(_giant["y"] - 10.0, 0.0) / 0.75 + 1.0
    if ankunft <= vergangen <= ankunft + 8.0:
        return _giant["x"]
    return None


def friedhof_reserviert(lage):
    if NAME != "giant_gy" or "Graveyard" not in lage.hand or not _giant:
        return False
    return time.time() - _giant["t"] <= max(_giant["y"] - 10.0, 0.0) / 0.75 + 9.0


def friedhof(lage):
    if NAME != "giant_gy" or not _bereit(lage, "Graveyard") or time.time() - _zuletzt.get("Graveyard", 0) < 8.0:
        return None
    x = _giant_am_turm(lage)
    if x is None:
        return None
    _zuletzt["Graveyard"] = time.time()
    links = x < MITTE_X
    steht = lage.turm_hp_links if links else lage.turm_hp_rechts
    if steht:
        return Zug("Graveyard", *platz(3.0 if links else 15.0, 6.0, True), "Friedhof auf den Turm")
    return Zug("Graveyard", *platz(MITTE_X, 2.0, True), "Friedhof auf den König")


def _verteidigen(lage, spuren, beantwortet):
    for s in sorted(spuren, key=lambda s: -s.einheit.y):
        name = s.einheit.name
        if s.id in beantwortet:
            continue
        for gruppe, optionen in PLAENE:
            if name not in gruppe:
                continue
            for karte, ort in optionen:
                if not _bereit(lage, karte) or not (p := ort(s, bis_wirkung(karte, s.einheit.x, s.einheit.y))):
                    continue
                beantwortet.add(s.id, bis_wirkung(karte) + 1.0)
                return Zug(karte, *platz(*p, alle()[karte].zauber), f"Konter: {karte} gegen {name}", s.id)
    return None
