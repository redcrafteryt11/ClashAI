import json
import time
import webbrowser
from datetime import datetime
from html import escape
from pathlib import Path
from crki.deck import NAME, datei
from crki.sehen.kartennamen import lesbar

ZIEL = Path("daten/statistik.html").resolve()
B, H = 640, 240
L, R, O, U = 46, 16, 16, 34
FARBEN = {"blau": "#5b9cf5", "gruen": "#4fc27a", "rot": "#e5604f", "gelb": "#e9b949", "lila": "#a67cf0", "grau": "#6b7280"}

STIL = """
*{box-sizing:border-box}body{margin:0;background:#0f1115;color:#e6e8eb;font-family:Segoe UI,Roboto,sans-serif}
.kopf{padding:28px 36px 8px}.kopf h1{margin:0;font-size:24px;font-weight:600}.kopf p{margin:6px 0 0;color:#8b929c;font-size:13px}
.zahlen{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;padding:16px 36px}
.zahl{background:#171a21;border:1px solid #232733;border-radius:12px;padding:16px 18px}
.zahl b{display:block;font-size:26px;font-weight:600}.zahl span{color:#8b929c;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.raster{display:grid;grid-template-columns:repeat(auto-fit,minmax(560px,1fr));gap:16px;padding:8px 36px 36px}
.karte{background:#171a21;border:1px solid #232733;border-radius:12px;padding:18px 20px}
.karte h2{margin:0 0 2px;font-size:15px;font-weight:600}.karte .info{color:#8b929c;font-size:12px;margin:0 0 10px}
.legende span{font-size:12px;color:#b9bec6;margin-right:14px}.legende i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.leer{color:#6b7280;font-size:13px;padding:40px 0;text-align:center}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:6px 4px;border-bottom:1px solid #232733;text-align:left}th{color:#8b929c;font-weight:500}
svg text{fill:#8b929c;font-size:11px}
"""


def legende(eintraege):
    return '<div class="legende">' + "".join(f'<span><i style="background:{FARBEN[f]}"></i>{escape(n)}</span>' for n, f in eintraege) + "</div>"


def achsen(maximum, prozent=True):
    teile = []
    for i in range(5):
        wert = maximum * i / 4
        y = H - U - (H - O - U) * i / 4
        text = f"{wert:.0%}" if prozent else f"{wert:.0f}"
        teile.append(f'<line x1="{L}" x2="{B - R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#232733"/><text x="{L - 8}" y="{y + 4:.1f}" text-anchor="end">{text}</text>')
    return "".join(teile)


def pos_x(i, n):
    return L + (B - L - R) * (i / max(n - 1, 1)) if n > 1 else (L + B - R) / 2


def pos_y(wert, maximum):
    return H - U - (H - O - U) * min(wert / maximum, 1)


def linien(reihen, beschriftung, maximum=1.0, prozent=True, punkte=None):
    n = max((len(w) for _, _, w in reihen), default=0)
    if n == 0:
        return '<div class="leer">Noch keine Daten</div>'
    svg = [achsen(maximum, prozent)]
    schritt = max(1, n // 8)
    for i in range(0, n, schritt):
        svg.append(f'<text x="{pos_x(i, n):.1f}" y="{H - 12}" text-anchor="middle">{escape(beschriftung(i))}</text>')
    for name, farbe, werte in reihen:
        p = [(pos_x(i, n), pos_y(w, maximum), w) for i, w in enumerate(werte) if w is not None]
        if len(p) > 1:
            svg.append(f'<polyline fill="none" stroke="{FARBEN[farbe]}" stroke-width="2.5" stroke-linejoin="round" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in p)}"/>')
        for x, y, w in p:
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{FARBEN[farbe]}"><title>{escape(name)}: {w:.0%}</title></circle>' if prozent else f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{FARBEN[farbe]}"><title>{escape(name)}: {w:.0f}</title></circle>')
    if punkte:
        svg.append(punkte(n))
    return f'<svg viewBox="0 0 {B} {H}" width="100%">{"".join(svg)}</svg>'


def balken(gruppen, reihen):
    n = len(gruppen)
    if n == 0:
        return '<div class="leer">Noch keine Daten</div>'
    svg = [achsen(1.0)]
    breite = (B - L - R) / n
    stab = min(28, breite * 0.7 / len(reihen))
    for i, name in enumerate(gruppen):
        mitte = L + breite * (i + 0.5)
        svg.append(f'<text x="{mitte:.1f}" y="{H - 12}" text-anchor="middle">{escape(name)}</text>')
        for j, (rname, farbe, werte) in enumerate(reihen):
            w = werte[i]
            if w is None:
                continue
            x = mitte - stab * len(reihen) / 2 + j * stab
            y = pos_y(w, 1.0)
            svg.append(f'<rect x="{x + 2:.1f}" y="{y:.1f}" width="{stab - 4:.1f}" height="{H - U - y:.1f}" rx="3" fill="{FARBEN[farbe]}"><title>{escape(rname)}: {w:.0%}</title></rect><text x="{x + stab / 2:.1f}" y="{y - 5:.1f}" text-anchor="middle" style="fill:#e6e8eb">{w:.0%}</text>')
    return f'<svg viewBox="0 0 {B} {H}" width="100%">{"".join(svg)}</svg>'


def karte(titel, info, inhalt, leg=""):
    return f'<div class="karte"><h2>{escape(titel)}</h2><p class="info">{escape(info)}</p>{leg}{inhalt}</div>'


def laden(pfad, standard):
    try:
        return json.loads(Path(pfad).read_text())
    except (OSError, ValueError):
        return standard


def erstellen():
    bot = datei("bot")
    spiele = [json.loads(z) for z in open(bot)] if bot.exists() else []
    gehirn = laden(datei("gehirn").with_name(f"verlauf_{NAME}.json"), [])
    modelle = laden("daten/modell/modell_verlauf.json", [])
    zeiten = laden("daten/modell/zeiten.json", {})
    siege = sum(s["sieg"] is True for s in spiele)
    niederlagen = sum(s["sieg"] is False for s in spiele)
    bewertet = siege + niederlagen
    quote = []
    for i in range(len(spiele)):
        f = [s["sieg"] for s in spiele[max(0, i - 9):i + 1] if s["sieg"] is not None]
        quote.append(sum(f) / len(f) if f else None)
    farbe_spiel = {True: FARBEN["gruen"], False: FARBEN["rot"], None: FARBEN["grau"]}

    def spielpunkte(n):
        return "".join(f'<rect x="{pos_x(i, n) - 4:.1f}" y="{O - 12}" width="8" height="8" rx="2" fill="{farbe_spiel[s["sieg"]]}"><title>Spiel {i + 1}: {"Sieg" if s["sieg"] else "Niederlage" if s["sieg"] is False else "unklar"}</title></rect>' for i, s in enumerate(spiele))

    zahlen = [
        ("Bot-Spiele", str(len(spiele))),
        ("Siegquote", f"{siege / bewertet:.0%}" if bewertet else "–"),
        ("Siege / Niederlagen", f"{siege} / {niederlagen}"),
        ("Erkennung deine Arena", f"{modelle[-1]['arena50']:.0%}" if modelle else "–"),
        ("Gehirn: richtige Karte", f"{gehirn[-1]['karte']:.0%}" if gehirn else "–"),
    ]
    kopf = f'<div class="kopf"><h1>ClashRoyaleKI · {escape(NAME)}</h1><p>Aktualisiert {datetime.now():%H:%M:%S} · lädt alle 10 Sekunden neu</p></div>'
    kacheln = '<div class="zahlen">' + "".join(f'<div class="zahl"><span>{escape(n)}</span><b>{escape(w)}</b></div>' for n, w in zahlen) + "</div>"
    teile = [
        karte("Siegquote", "Gleitend über die letzten 10 Spiele, oben ein Kästchen pro Spiel", linien([("Siegquote", "blau", quote)], lambda i: str(i + 1), punkte=spielpunkte),
              legende([("Siegquote", "blau"), ("Sieg", "gruen"), ("Niederlage", "rot"), ("unklar", "grau")])),
        karte("Erkennungsmodelle", "Anteil richtig erkannter Truppen (mAP50). Grüne Arena ab Kaggle 2 mit strengerem Prüfsatz", balken([m["name"] for m in modelle], [("Deine Arena", "gelb", [m["arena50"] for m in modelle]), ("Grüne Arena", "gruen", [m.get("gruen50") for m in modelle])]),
              legende([("Deine Arena", "gelb"), ("Grüne Arena", "gruen")])),
        karte("Gehirn nach jedem Training", "Wie oft es die Karte bzw. den Ort eines echten Spielers trifft", linien([("richtige Karte", "blau", [v["karte"] for v in gehirn]), ("Ort auf 1 Feld genau", "lila", [v["ort"] for v in gehirn])], lambda i: f"T{i + 1}"),
              legende([("richtige Karte", "blau"), ("Ort auf 1 Feld genau", "lila")])),
        karte("Eigene Züge pro Spiel", "Wie aktiv der Bot spielt", linien([("Züge", "gruen", [sum(z["seite"] == 0 for z in s["zuege"]) for s in spiele])], lambda i: str(i + 1), maximum=max([40] + [sum(z["seite"] == 0 for z in s["zuege"]) for s in spiele]), prozent=False)),
    ]
    if zeiten:
        zeilen = "".join(f"<tr><td>{escape(lesbar(k))}</td><td>{v['median']:.2f} s</td><td>{v['p10']:.2f} – {v['p90']:.2f} s</td><td>{v['anzahl']}</td></tr>" for k, v in sorted(zeiten.items()))
        teile.append(karte("Gemessene Einsatzzeiten", "Aus kalibrieren.py", f"<table><tr><th>Karte</th><th>Median</th><th>Bereich</th><th>Messungen</th></tr>{zeilen}</table>"))
    ZIEL.write_text(f'<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="10"><title>ClashRoyaleKI Statistik</title><style>{STIL}</style></head><body>{kopf}{kacheln}<div class="raster">{"".join(teile)}</div></body></html>', encoding="utf-8")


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
