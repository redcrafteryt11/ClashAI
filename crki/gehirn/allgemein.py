from crki.gehirn.push import bewerte
from crki.gehirn.regeln import BRUECKE_Y, Zug, platz
from crki.karten import alle, karte

WARNUNG_Y = 12.5
LINKS_X, RECHTS_X, MITTE_X = 3.5, 14.5, 9.0
ANTI_TANK = {"InfernoTower", "InfernoDragon", "MiniPekka", "Pekka", "Hunter", "Assassin", "Prince", "DarkPrince", "SkeletonArmy", "Guards", "Barbarians", "GoblinGang"}
PUSH_BEREIT = 9.3


def _k(name):
    return karte(name) if name in alle() else None


def _spielbar(lage):
    return [karte(n) for n in lage.hand if n in alle() and karte(n).kosten <= lage.elixier]


def _gegner(lage):
    return [e for e in lage.einheiten if not e.eigen and not e.zauber and _k(e.name) and not (_k(e.name).gebaeude and e.y < BRUECKE_Y)]


def _gruppe(einheiten, ziel, abstand=2.5):
    return [e for e in einheiten if abs(e.x - ziel.x) < abstand and abs(e.y - ziel.y) < abstand]


def _wert(gruppe):
    anzahl = {}
    for e in gruppe:
        anzahl[e.name] = anzahl.get(e.name, 0) + 1
    return sum(_k(n).kosten * min(c / max(_k(n).anzahl, 1), 1) for n, c in anzahl.items())


def vor_turm(x, y, jetzt_y):
    if y > 21.0 and (abs(x - LINKS_X) < 2.5 or abs(x - RECHTS_X) < 2.5):
        return max(21.0, jetzt_y)
    return y


def _vorhalt(e, sekunden=0.8):
    k = _k(e.name)
    tempo = (k.tempo if k else 60) / 60
    return e.x, vor_turm(e.x, min(e.y + tempo * sekunden, 31), e.y)


def gebaeude_ort(x, y):
    seite = 1 if x >= MITTE_X else -1
    if y < 18.0:
        return MITTE_X + seite * 1.0, 20.0
    return x - seite * 2.5, min(y + 1.5, 23.0)


def _zug(k, x, y, grund):
    return Zug(k.name, *platz(x, y, k.zauber), grund)


def _seite(x):
    return LINKS_X if x < MITTE_X else RECHTS_X


def _verteidiger_punkte(k, bedrohung):
    b = _k(bedrohung.name)
    if k.zauber:
        return -1
    if bedrohung.luft and not k.trifft_luft:
        return -1
    punkte = 3
    if b.nur_gebaeude and k.gebaeude:
        punkte += 6
    elif b.tank or b.nur_gebaeude:
        punkte += k.dps / 40 + (4 if k.name in ANTI_TANK else 0) + (2 if k.schwarm and not bedrohung.luft else 0)
    elif b.schwarm:
        punkte += (5 if k.flaeche else 0) + k.hp / 400
    else:
        punkte += k.dps / 50 + k.hp / 500
    if k.nur_gebaeude:
        return -1
    if b.flaeche and b.reichweite < 2 and k.schwarm:
        punkte -= 5
    if k.gebaeude and b.reichweite >= 4 and not b.nur_gebaeude:
        return -1
    return punkte - k.kosten * 0.5


def verteidigen(lage):
    feinde = sorted((e for e in _gegner(lage) if e.y >= WARNUNG_Y), key=lambda e: -e.y)
    if not feinde:
        return None
    karten = _spielbar(lage)
    vorne = feinde[0]
    gruppe = _gruppe(feinde, vorne)
    zauber = [k for k in karten if k.zauber and k.flaeche >= 2 and k.kosten <= 4]
    zauber = [z for z in zauber if _zauber_wert(z, gruppe) >= z.kosten]
    if len(gruppe) >= 3 and zauber and any(_k(e.name).schwarm for e in gruppe):
        z = min(zauber, key=lambda k: k.kosten)
        return _zug(z, *_vorhalt(vorne, 0.5), f"{z.name} auf Schwarm")
    bedrohung = max(feinde[:4], key=lambda e: _k(e.name).kosten)
    b = _k(bedrohung.name)
    bewertet = sorted(((_verteidiger_punkte(k, bedrohung), k) for k in karten), key=lambda t: -t[0])
    if not bewertet or bewertet[0][0] <= 0:
        return None
    k = bewertet[0][1]
    if k.gebaeude:
        return _zug(k, *gebaeude_ort(bedrohung.x, bedrohung.y), f"{k.name} zieht {b.name} weg")
    if k.fern:
        x = (MITTE_X - 3.0 if bedrohung.x < MITTE_X else MITTE_X + 3.0) if k.name == "Witch" else (MITTE_X - 2.5 if bedrohung.x < MITTE_X else MITTE_X + 2.5)
        y = 26.0 if k.name == "Witch" else min(max(bedrohung.y + 3.0, 21.5), 23.5)
        return _zug(k, x, y, f"{k.name} schießt aus der Mitte auf {b.name}")
    x = bedrohung.x + (MITTE_X - bedrohung.x) * 0.4
    return _zug(k, x, max(bedrohung.y + 2.5, 18.5), f"{k.name} gegen {b.name}")


def _zauber_wert(z, gruppe):
    anzahl = {}
    for e in gruppe:
        anzahl[e.name] = anzahl.get(e.name, 0) + 1
    wert = 0
    for n, c in anzahl.items():
        k = _k(n)
        anteil = min(1, z.schaden / max(k.hp, 1))
        wert += k.kosten * min(c / max(k.anzahl, 1), 1) * anteil
    return wert


def zaubern(lage):
    feinde = [e for e in _gegner(lage) if e.y < BRUECKE_Y + 2]
    karten = [k for k in _spielbar(lage) if k.zauber and k.flaeche >= 2]
    for z in sorted(karten, key=lambda k: -k.kosten):
        for e in feinde:
            gruppe = _gruppe(feinde, e, z.flaeche)
            if len(gruppe) >= 2 and _zauber_wert(z, gruppe) >= z.kosten + 1:
                return _zug(z, *_vorhalt(e, 0.9), f"{z.name} auf {len(gruppe)} Truppen")
    return None


def angreifen(lage):
    karten = _spielbar(lage)
    eigene = [e for e in lage.einheiten if e.eigen and _k(e.name)]
    wincon = next((e for e in eigene if _k(e.name).nur_gebaeude), None)
    seite = LINKS_X if lage.turm_hp_links <= lage.turm_hp_rechts else RECHTS_X
    if wincon:
        unterstuetzung = sorted((k for k in karten if not k.zauber and not k.gebaeude and not k.nur_gebaeude), key=lambda k: -k.dps)
        if unterstuetzung and lage.elixier >= unterstuetzung[0].kosten + 1:
            k = unterstuetzung[0]
            return _zug(k, wincon.x, min(wincon.y + (3 if k.fern else 1.5), 30.0), f"{k.name} hinter {wincon.name}")
        return None
    for k in sorted((k for k in karten if k.nur_gebaeude), key=lambda k: -k.kosten):
        b = bewerte(lage.elixier, lage.gegner, k.name, 6 if k.tempo >= 90 else 9)
        if b.pushen or lage.elixier >= PUSH_BEREIT:
            y = 17.5 if k.tempo >= 60 or lage.elixier < 9.8 else 29.5
            return _zug(k, seite, y, f"{k.name}-Push: {b.grund}")
    if lage.elixier >= PUSH_BEREIT:
        guenstig = sorted((k for k in karten if not k.zauber), key=lambda k: k.kosten)
        if guenstig:
            k = guenstig[0]
            return _zug(k, MITTE_X - 2.5 if seite == LINKS_X else MITTE_X + 2.5, 30.5, f"Elixier voll, {k.name} hinten zum Durchrotieren")
    return None


def entscheide(lage):
    for regel in (verteidigen, zaubern, angreifen):
        if zug := regel(lage):
            return zug
    return None
