import json
import time
import webbrowser
from pathlib import Path
from crki.deck import NAME, datei

ZIEL = Path("daten/statistik.html").resolve()
B, H, R = 760, 260, 44


def linie(punkte, farbe):
    if len(punkte) < 2:
        return ""
    return f'<polyline fill="none" stroke="{farbe}" stroke-width="2.5" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in punkte)}"/>'


def diagramm(titel, reihen, n, punkte_extra=""):
    def pos(i, wert):
        return R + (B - 2 * R) * (i / max(n - 1, 1)), H - R - (H - 2 * R) * wert
    gitter = "".join(f'<line x1="{R}" x2="{B - R}" y1="{pos(0, w)[1]}" y2="{pos(0, w)[1]}" stroke="#333"/><text x="{R - 8}" y="{pos(0, w)[1] + 4}" fill="#999" font-size="12" text-anchor="end">{w:.0%}</text>' for w in (0, 0.25, 0.5, 0.75, 1))
    linien = "".join(linie([pos(i, w) for i, w in enumerate(werte) if w is not None], farbe) for _, farbe, werte in reihen)
    legende = "".join(f'<span style="color:{farbe};margin-right:18px">&#9632; {name}</span>' for name, farbe, _ in reihen)
    extra = punkte_extra(pos) if punkte_extra else ""
    return f'<h2>{titel}</h2><div>{legende}</div><svg width="{B}" height="{H}">{gitter}{linien}{extra}<text x="{B - R}" y="{H - 12}" fill="#999" font-size="12" text-anchor="end">{n} Einträge</text></svg>'


def erstellen():
    bot = datei("bot")
    spiele = [json.loads(z) for z in open(bot)] if bot.exists() else []
    verlauf_datei = datei("gehirn").with_name(f"verlauf_{NAME}.json")
    verlauf = json.loads(verlauf_datei.read_text()) if verlauf_datei.exists() else []
    quote = []
    for i in range(len(spiele)):
        fenster = [s["sieg"] for s in spiele[max(0, i - 9):i + 1] if s["sieg"] is not None]
        quote.append(sum(fenster) / len(fenster) if fenster else None)
    farben = {True: "#3c3", False: "#e44", None: "#888"}

    def punkte(pos):
        return "".join(f'<circle cx="{pos(i, 1.04)[0]:.1f}" cy="{pos(i, 1.04)[1]:.1f}" r="4" fill="{farben[s["sieg"]]}"/>' for i, s in enumerate(spiele))

    siege = sum(s["sieg"] is True for s in spiele)
    niederlagen = sum(s["sieg"] is False for s in spiele)
    teile = [
        f"<h1>ClashRoyaleKI – {NAME}</h1><p>{len(spiele)} Bot-Spiele: {siege} Siege, {niederlagen} Niederlagen, {len(spiele) - siege - niederlagen} unklar</p>",
        diagramm("Siegquote (letzte 10 Spiele)", [("Siegquote", "#4af", quote)], len(spiele), punkte),
        diagramm("Gehirn nach jedem Training", [("richtige Karte", "#fb3", [v["karte"] for v in verlauf]), ("Ort auf 1 Feld genau", "#c6f", [v["ort"] for v in verlauf])], len(verlauf)),
        modelle_diagramm(),
        diagramm("Eigene Züge pro Spiel (geteilt durch 50)", [("Züge", "#6c9", [min(sum(z["seite"] == 0 for z in s["zuege"]) / 50, 1) for s in spiele])], len(spiele)),
    ]
    ZIEL.write_text(f'<html><head><meta charset="utf-8"><meta http-equiv="refresh" content="10"><title>Statistik</title></head><body style="background:#111;color:#eee;font-family:sans-serif;padding:20px">{"".join(teile)}</body></html>', encoding="utf-8")


def modelle_diagramm():
    datei = Path("daten/modell/modell_verlauf.json")
    modelle = json.loads(datei.read_text()) if datei.exists() else []
    if not modelle:
        return ""
    namen = " · ".join(f"{i + 1}: {m['name']} ({m['datum']})" for i, m in enumerate(modelle))
    return diagramm("Erkennungsmodelle: deine Arena und grüne Arena (mAP50)", [("deine Arena", "#f84", [m["arena50"] for m in modelle]), ("grüne Arena", "#4c4", [m.get("gruen50") for m in modelle])], len(modelle)) + f"<p style='color:#999'>{namen}. Grüne Arena ab Kaggle 2 mit strengerem Prüfsatz, nicht direkt vergleichbar.</p>"


def main():
    erstellen()
    webbrowser.open(ZIEL.as_uri())
    print("Statistik läuft live, die Seite aktualisiert sich alle 10 Sekunden. Strg+C zum Beenden")
    try:
        while True:
            time.sleep(10)
            erstellen()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
