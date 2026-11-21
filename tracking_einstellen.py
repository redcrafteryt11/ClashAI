import bisect
import json
from collections import defaultdict
import random
from crki.versionen import sichern
from crki.zustand.gegner_spur import AUFZEICHNEN, PARAMETER

KOMBIS = [(0.35, 0.05), (0.45, 0.10), (0.55, 0.15), (0.65, 0.15), (0.65, 0.20), (0.75, 0.25), (0.85, 0.35)]
HORIZONTE = (0.3, 0.7, 1.0)


def spuren_laden():
    roh = defaultdict(list)
    for zeile in open(AUFZEICHNEN):
        teile = zeile.split()
        if len(teile) == 5:
            roh[(teile[0], teile[1])].append(tuple(map(float, teile[2:])))
    spuren = []
    for schluessel, punkte in roh.items():
        aktiv = []
        for t, x, y in sorted(punkte):
            passend = min((s for s in aktiv if t - s[-1][0] < 0.4 and abs(s[-1][1] - x) + abs(s[-1][2] - y) < 2.5), key=lambda s: abs(s[-1][1] - x) + abs(s[-1][2] - y), default=None)
            if passend:
                passend.append((t, x, y))
            else:
                aktiv.append([(t, x, y)])
        spuren += [(punkte_spiel, s) for s in aktiv if len(s) >= 10 for punkte_spiel in [schluessel[0]]]
    return spuren


def zustand(spur, i, j):
    t0, x0, y0 = spur[max(i - 5, 0)]
    t1, x1, y1 = spur[i]
    t2, x2, y2 = spur[j]
    vor = ((x1 - x0) / max(t1 - t0, 0.05), (y1 - y0) / max(t1 - t0, 0.05))
    nach = ((x2 - x1) / max(t2 - t1, 0.05), (y2 - y1) / max(t2 - t1, 0.05))
    a, b = (vor[0] ** 2 + vor[1] ** 2) ** 0.5, (nach[0] ** 2 + nach[1] ** 2) ** 0.5
    if b < 0.2:
        return "steht"
    if a > 0.3 and (vor[0] * nach[0] + vor[1] * nach[1]) / (a * b) < 0.5:
        return "dreht"
    return "laeuft"


def fehler(spur, alpha, beta):
    zeiten = [p[0] for p in spur]
    x, y, vx, vy, t = spur[0][1], spur[0][2], 0.0, 0.0, spur[0][0]
    summe = defaultdict(list)
    for i, (tm, mx, my) in enumerate(spur[1:], 1):
        dt = max(tm - t, 0.02)
        px, py = x + vx * dt, y + vy * dt
        fx, fy = mx - px, my - py
        x, y = px + alpha * fx, py + alpha * fy
        vx, vy = vx + beta * fx / dt, vy + beta * fy / dt
        t = tm
        if i < 3:
            continue
        for h in HORIZONTE:
            j = bisect.bisect_left(zeiten, tm + h)
            if j < len(spur) and abs(spur[j][0] - tm - h) < 0.1:
                f = ((x + vx * h - spur[j][1]) ** 2 + (y + vy * h - spur[j][2]) ** 2) ** 0.5
                summe[h].append(f)
                if h == 0.7:
                    summe[zustand(spur, i, j)].append(f)
    return summe


def bewerten(spuren, alpha, beta):
    gesamt = defaultdict(list)
    for _, s in spuren:
        for k, w in fehler(s, alpha, beta).items():
            gesamt[k] += w
    return {k: sum(w) / len(w) for k, w in gesamt.items() if w}


def main():
    spuren = spuren_laden()
    print(f"{len(spuren)} Gegner-Spuren aus {AUFZEICHNEN}")
    if len(spuren) < 20:
        print("Zu wenig Daten, spiel erst ein paar Runden mit dem Bot.")
        return
    spiele = sorted({sp for sp, _ in spuren})
    random.Random(0).shuffle(spiele)
    kontrolle = set(spiele[:max(1, len(spiele) * 3 // 10)])
    lernen = [s for s in spuren if s[0] not in kontrolle]
    pruefen = [s for s in spuren if s[0] in kontrolle] or lernen
    print(f"{len(spiele)} Runden: {len(spiele) - len(kontrolle)} zum Einstellen, {len(kontrolle)} zur Kontrolle")
    beste = None
    for alpha, beta in KOMBIS:
        w = bewerten(lernen, alpha, beta)
        schnitt = sum(w[h] for h in HORIZONTE if h in w) / max(sum(h in w for h in HORIZONTE), 1)
        print(f"alpha {alpha:.2f} beta {beta:.2f} | Fehler in Feldern: " + ", ".join(f"{h} s: {w.get(h, 0):.2f}" for h in HORIZONTE))
        if beste is None or schnitt < beste[0]:
            beste = (schnitt, alpha, beta)
    alt = json.loads(PARAMETER.read_text()) if PARAMETER.exists() else [0.65, 0.15]
    neu_w, alt_w = bewerten(pruefen, beste[1], beste[2]), bewerten(pruefen, *alt)
    for name, w in (("bisher", alt_w), ("neu", neu_w)):
        print(f"Kontrolle {name}: nach 0,7 s laeuft {w.get('laeuft', 0):.2f}, steht {w.get('steht', 0):.2f}, dreht {w.get('dreht', 0):.2f} Felder")
    if neu_w.get(0.7, 99) <= alt_w.get(0.7, 99):
        PARAMETER.write_text(json.dumps([beste[1], beste[2]]))
        sichern(PARAMETER, "tracking", {"alpha": beste[1], "beta": beste[2], "fehler_0_7": round(neu_w.get(0.7, 0), 3)})
        print(f"Übernommen: alpha {beste[1]} beta {beste[2]}. Gilt ab dem nächsten Bot-Start.")
    else:
        print("Neue Einstellung war in den Kontrollrunden nicht besser, alte bleibt.")


if __name__ == "__main__":
    main()
