from dataclasses import dataclass, field
from crki.karten import alle, karte
from crki.gehirn.push import bewerte

BRUECKE_Y = 16
WARNUNG_Y = 13
LINKS_X, RECHTS_X = 3, 14
TANKS = {"Giant", "Golem", "HogRider", "Pekka", "RoyalGiant", "GoblinGiant", "ElectroGiant", "BattleRam", "RamRider", "Balloon", "LavaHound", "MegaKnight", "ElixirGolem", "GiantSkeleton"}
SCHWARM = {"Skeletons", "SkeletonArmy", "Goblins", "SpearGoblins", "GoblinGang", "Minions", "MinionHorde", "Bats", "Barbarians", "Guards", "FireSpirits", "IceSpirits", "Wallbreakers", "Rascals", "RoyalRecruits"}
WERTVOLL = {"Musketeer", "Wizard", "Witch", "Princess", "ElectroWizard", "IceWizard", "MagicArcher", "Executioner", "BabyDragon", "Firecracker", "Hunter", "Sparky", "ThreeMusketeers", "DartGoblin", "Bowler"}
GEGEN_LUFT = ("Musketeer", "Minions", "Archer")
GEGEN_TANK = ("MiniPekka", "Knight", "Minions")
GEGEN_BODEN = ("Knight", "MiniPekka", "Archer", "Musketeer")


@dataclass(frozen=True)
class Einheit:
    name: str
    x: float
    y: float
    luft: bool = False
    eigen: bool = False
    roh: str = ""

    @property
    def zauber(self):
        return self.name in alle() and karte(self.name).art == "spell"


@dataclass
class Lage:
    elixier: float
    hand: list
    gegner: object
    einheiten: list = field(default_factory=list)
    turm_hp_links: int = 1
    turm_hp_rechts: int = 1


@dataclass(frozen=True)
class Zug:
    karte: str
    x: float
    y: float
    grund: str
    ziel: int = -1


TUERME = ((1.5, 21.0, 5.5, 25.0), (12.5, 21.0, 16.5, 25.0), (6.5, 25.0, 11.5, 31.0))


def platz(x, y, zauber=False):
    x = min(max(x, 0.5), 17.5)
    if zauber:
        return x, min(max(y, 0.5), 31.5)
    y = min(max(y, 17.5), 30.5)
    for x0, y0, x1, y1 in TUERME:
        if x0 <= x <= x1 and y0 <= y <= y1:
            y = y0 - 0.5
    return x, y


def _zug(k, x, y, grund):
    return Zug(k, *platz(x, y, karte(k).art == "spell"), grund)


def _gebaeude(e):
    return e.name in alle() and karte(e.name).art == "building" and e.y < BRUECKE_Y


def _spielbar(lage, kandidaten):
    for k in kandidaten:
        if k in lage.hand and karte(k).kosten <= lage.elixier:
            return k
    return None


def _schwaechere_seite(lage):
    return LINKS_X if lage.turm_hp_links <= lage.turm_hp_rechts else RECHTS_X


def verteidigen(lage):
    angreifer = sorted((e for e in lage.einheiten if not e.eigen and not e.zauber and not _gebaeude(e) and e.y >= WARNUNG_Y), key=lambda e: -e.y)
    if not angreifer:
        return None
    gruppe = [e for e in angreifer if abs(e.x - angreifer[0].x) < 3 and abs(e.y - angreifer[0].y) < 3]
    if sum(e.name in SCHWARM for e in gruppe) >= 3 and (k := _spielbar(lage, ("Arrows",))):
        z = angreifer[0]
        return _zug(k, z.x, z.y, "Schwarm auf unserer Seite")
    ziel = next((e for e in angreifer if e.name in TANKS), angreifer[0])
    kandidaten = GEGEN_LUFT if ziel.luft else GEGEN_TANK if ziel.name in TANKS else GEGEN_BODEN
    k = _spielbar(lage, kandidaten)
    if not k:
        return None
    x = 8.5 + (ziel.x - 8.5) * 0.5
    return _zug(k, x, min(ziel.y + 2.5, 26.5), f"Verteidigung gegen {ziel.name}")


def zaubern(lage):
    feind = [e for e in lage.einheiten if not e.eigen and not e.zauber and e.y < BRUECKE_Y]
    for z in feind:
        nah = [e for e in feind if abs(e.x - z.x) < 2.5 and abs(e.y - z.y) < 2.5]
        wert = sum(karte(e.name).kosten for e in nah if e.name in alle())
        if wert >= 6 and any(e.name in WERTVOLL for e in nah) and (k := _spielbar(lage, ("Fireball",))):
            return _zug(k, z.x, z.y, "Feuerball auf wertvolle Gruppe")
    return None


def angreifen(lage):
    eigene_giant = any(e.eigen and e.name == "Giant" for e in lage.einheiten)
    x = _schwaechere_seite(lage)
    if "Giant" in lage.hand and not eigene_giant:
        b = bewerte(lage.elixier, lage.gegner, "Giant", 8)
        if b.pushen or lage.elixier >= 9.5:
            return _zug("Giant", x, 17.5, f"Giant-Push: {b.grund}")
    riese = next((e for e in lage.einheiten if e.eigen and e.name == "Giant"), None)
    if riese and (k := _spielbar(lage, ("Musketeer", "Archer", "Minions"))):
        return _zug(k, riese.x, riese.y + 2.5, "Unterstützung hinter dem Riesen")
    if lage.elixier >= 9.5 and (k := _spielbar(lage, ("Musketeer", "Archer", "Knight"))):
        return _zug(k, x, 20.5, "Elixier voll, Unterstützung vor dem Turm")
    return None


def entscheide(lage):
    for regel in (verteidigen, zaubern, angreifen):
        if zug := regel(lage):
            return zug
    return None
