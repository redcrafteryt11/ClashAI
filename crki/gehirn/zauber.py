import time
from crki.karten import alle

SCHWELLE = {"Arrows": 4.0, "Snowball": 2.7}
NOTFALL = {"Arrows": 3.0, "Snowball": 1.5}
WELLEN = {"Arrows": 3.0, "Snowball": 1.0}
SPERRE = 2.5
_sperren = []


def _gegner(einheiten):
    return [e for e in einheiten if not e.eigen and e.name in alle() and not alle()[e.name].zauber and not alle()[e.name].gebaeude]


def wert(name, einheiten, x, y):
    z = alle()[name]
    getroffen = []
    for e in _gegner(einheiten):
        if (e.x - x) ** 2 + (e.y - y) ** 2 <= z.flaeche ** 2 and all(g.name != e.name or abs(g.x - e.x) + abs(g.y - e.y) > 0.6 for g in getroffen):
            getroffen.append(e)
    anzahl = {}
    for e in getroffen:
        anzahl[e.name] = anzahl.get(e.name, 0) + 1
    summe = 0.0
    for n, c in anzahl.items():
        k = alle()[n]
        summe += k.kosten * min(c / max(k.anzahl, 1), 1) * min(1, WELLEN[name] * z.schaden / max(k.hp, 1))
    notfall = any(e.y >= 19.0 or alle()[e.name].nur_gebaeude and e.y >= 16.5 for e in getroffen)
    return summe, notfall


def gesperrt(x, y):
    jetzt = time.time()
    _sperren[:] = [s for s in _sperren if s[2] > jetzt]
    return any((x - sx) ** 2 + (y - sy) ** 2 <= (r + 1.0) ** 2 for sx, sy, _, r in _sperren)


def pruefen(zug, einheiten):
    if not zug or zug.karte not in SCHWELLE:
        return zug
    if gesperrt(zug.x, zug.y):
        return None
    if "GoblinBarrel" not in zug.grund:
        w, notfall = wert(zug.karte, einheiten, zug.x, zug.y)
        if w < SCHWELLE[zug.karte] and not (notfall and w >= NOTFALL[zug.karte]):
            return None
    _sperren.append((zug.x, zug.y, time.time() + SPERRE, alle()[zug.karte].flaeche))
    return zug
