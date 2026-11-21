import json
from collections import defaultdict
import numpy as np
from crki.sehen.kartennamen import lesbar
from crki.karten import alle
from crki.versionen import sichern
from crki.zeiten import GEMESSEN_DATEI, PROTOKOLL, gruppe

MINDESTENS = 8


def main():
    if not PROTOKOLL.exists():
        print("Noch keine Messungen. Lass erst den Bot ein paar Spiele spielen.")
        return
    print("Gemessen werden nur Zauber. Truppen brauchen im Spiel immer 1 Sekunde, bis sie loslaufen, auch wenn man sie früher sieht.")
    werte = defaultdict(list)
    for zeile in open(PROTOKOLL):
        m = json.loads(zeile)
        if 0.05 < m["sekunden"] < 3.0 and m["karte"] in alle() and alle()[m["karte"]].zauber:
            werte[m["karte"]].append(m["sekunden"])
            if m["karte"] in alle() and alle()[m["karte"]].zauber:
                werte[f"{m['karte']}_{gruppe(m['entfernung'])}"].append(m["sekunden"])
    ergebnis = {}
    for karte, w in sorted(werte.items()):
        a = np.asarray(w)
        if len(a) >= 5:
            median = np.median(a)
            mad = max(np.median(np.abs(a - median)), 0.03)
            a = a[np.abs(a - median) <= 4 * mad]
        status = "übernommen" if len(a) >= MINDESTENS else f"zu wenig (ab {MINDESTENS})"
        print(f"{lesbar(karte):<18} {len(a):>3} Messungen | Median {np.median(a):.2f} s | P10 {np.percentile(a, 10):.2f} | P90 {np.percentile(a, 90):.2f} | {status}")
        if len(a) >= MINDESTENS:
            ergebnis[karte] = {"median": float(np.median(a)), "p10": float(np.percentile(a, 10)), "p90": float(np.percentile(a, 90)), "anzahl": len(a)}
    GEMESSEN_DATEI.parent.mkdir(parents=True, exist_ok=True)
    GEMESSEN_DATEI.write_text(json.dumps(ergebnis, indent=1))
    sichern(GEMESSEN_DATEI, "zeiten", {k: round(v["median"], 3) for k, v in ergebnis.items()})
    print(f"Gespeichert in {GEMESSEN_DATEI}. Der Bot nutzt die Werte ab dem nächsten Start.")


if __name__ == "__main__":
    main()
