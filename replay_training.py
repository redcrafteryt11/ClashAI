import json
import time
import random
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from crki.karten import alle
from crki.deck import NAME, datei
from crki.replay.merkmale import BREITE, DECK, HOEHE, VOKABEL, basis, merkmale
from crki.replay.netz import KARTEN, ReplayGehirn
from crki.sehen.kartennamen import zu_karte

VERLAUF = datei("gehirn").with_name(f"verlauf_{NAME}.json")
QUELLE = datei("replays")
EIGENE = datei("eigene")
BOT = datei("bot")
GEWICHT_BOT = {True: 1.5, None: 0.6, False: 0.3}
ZIEL = datei("gehirn")
WARTEN = len(DECK)
GEWICHT_GLEICH = {8: 1.0, 7: 0.8, 6: 0.5}
GEWICHT_EIGENE = 2.0


def normalisieren(spiel):
    if spiel.get("normalisiert"):
        return spiel["zuege"]
    zuege = []
    for z in spiel["zuege"]:
        if z["kind"] != "play_card" or z["grid_x"] is None:
            continue
        eigen = z["side"] == spiel["seite"]
        gx, gy = z["grid_x"], z["grid_y"]
        if spiel["seite"] == "team":
            x, y = gx + 0.5, 31 - gy + 0.5
        else:
            x, y = 17 - gx + 0.5, gy + 0.5
        zuege.append({"karte": basis(z["card_key"]), "seite": 0 if eigen else 1, "x": x, "y": y, "zeit": z["time_seconds"]})
    return zuege


def entscheidungen(zuege):
    eigene = [z for z in zuege if z["seite"] == 0 and z["karte"] in DECK]
    ergebnis = []
    for z in eigene:
        feld = min(int(z["y"]), HOEHE - 1) * BREITE + min(int(z["x"]), BREITE - 1)
        ergebnis.append((z["zeit"] - 0.05, DECK.index(z["karte"]), feld))
    ende = zuege[-1]["zeit"] if zuege else 0
    t = 3.0
    while t < ende:
        if not any(t <= z["zeit"] < t + 1.0 for z in eigene):
            ergebnis.append((t, WARTEN, 0))
        t += 1.5
    return ergebnis


class Daten(Dataset):
    def __init__(self, spiele, vokabel, kosten):
        self.spiele, self.vokabel, self.kosten = spiele, vokabel, kosten
        self.index = [(i, *e) for i, s in enumerate(spiele) for e in entscheidungen(s["zuege"])]

    def __len__(self):
        return len(self.index)

    def __getitem__(self, n):
        i, t, wahl, feld = self.index[n]
        s = self.spiele[i]
        karten, ereignisse, allgemein = merkmale(s["zuege"], t, self.vokabel, self.kosten)
        return karten, ereignisse, allgemein, wahl, feld, (1.0 if s["sieg"] else 0.4) * s["gewicht"]


def main():
    spiele = []
    for quelle, art in ((QUELLE, "replay"), (EIGENE, "eigen"), (BOT, "bot")):
        if not quelle.exists():
            continue
        with open(quelle) as d:
            for zeile in d:
                s = json.loads(zeile)
                zuege = normalisieren(s)
                if len(zuege) > 10:
                    gewicht = GEWICHT_EIGENE if art == "eigen" else GEWICHT_BOT[s["sieg"]] if art == "bot" else GEWICHT_GLEICH.get(s.get("gleich", 8), 0.5)
                    spiele.append({"zuege": zuege, "sieg": bool(s["sieg"]) or art == "bot", "gewicht": gewicht})
    print(f"davon {sum(1 for _ in open(BOT)) if BOT.exists() else 0} Spiele vom Bot selbst")
    print(f"Deck {NAME}: {sum(s['gewicht'] == GEWICHT_EIGENE for s in spiele)} eigene Spiele")
    namen = sorted({z["karte"] for s in spiele for z in s["zuege"]})
    vokabel = {n: i + 2 for i, n in enumerate(namen)}
    VOKABEL.parent.mkdir(parents=True, exist_ok=True)
    VOKABEL.write_text(json.dumps(vokabel))
    kosten = {}
    for n in namen:
        rf, _ = zu_karte(n)
        if rf in alle():
            kosten[n] = alle()[rf].kosten
    random.Random(0).shuffle(spiele)
    test = len(spiele) // 10
    lern, pruef = Daten(spiele[test:], vokabel, kosten), Daten(spiele[:test], vokabel, kosten)
    print(f"{len(spiele)} Spiele, {len(lern)} Lernbeispiele, {len(pruef)} Testbeispiele")
    gpu = "cuda" if torch.cuda.is_available() else "cpu"
    netz = ReplayGehirn(len(vokabel) + 2).to(gpu)
    opt = torch.optim.AdamW(netz.parameters(), lr=3e-4, weight_decay=0.01)
    lern_lader = DataLoader(lern, batch_size=512, shuffle=True, num_workers=6, persistent_workers=True)
    pruef_lader = DataLoader(pruef, batch_size=1024, num_workers=4)
    bestes, beste_werte = 0.0, (0.0, 0.0)
    for runde in range(12):
        netz.train()
        for schritt, (k, e, a, w, f, g) in enumerate(lern_lader):
            k, e, a, w, f, g = k.to(gpu), e.to(gpu), a.to(gpu), w.to(gpu), f.to(gpu), g.to(gpu).float()
            wahl, ort = netz(k, e, a, w)
            verlust = (torch.nn.functional.cross_entropy(wahl, w, reduction="none") * g).mean()
            gelegt = w != len(DECK)
            if gelegt.any():
                verlust = verlust + (torch.nn.functional.cross_entropy(ort[gelegt], f[gelegt], reduction="none") * g[gelegt]).mean()
            opt.zero_grad()
            verlust.backward()
            opt.step()
            if schritt % 500 == 0:
                print(f"  Runde {runde + 1}, Schritt {schritt}/{len(lern_lader)}, Fehler {verlust.item():.3f}")
        netz.eval()
        richtig_karte = richtig_ort = anzahl_karte = anzahl_ort = 0
        with torch.no_grad():
            for k, e, a, w, f, g in pruef_lader:
                k, e, a, w, f = k.to(gpu), e.to(gpu), a.to(gpu), w.to(gpu), f.to(gpu)
                wahl, ort = netz(k, e, a, w)
                gelegt = w != len(DECK)
                karten_wahl = wahl[:, :len(DECK)].masked_fill(a[:, 6:14] == 0, -1e9)
                richtig_karte += (karten_wahl.argmax(1)[gelegt] == w[gelegt]).sum().item()
                anzahl_karte += gelegt.sum().item()
                fx, fy = f % BREITE, f // BREITE
                o = ort.argmax(1)
                nah = ((o % BREITE - fx).abs() <= 1) & ((o // BREITE - fy).abs() <= 1)
                richtig_ort += nah[gelegt].sum().item()
                anzahl_ort += gelegt.sum().item()
        karte, ort_q = richtig_karte / max(anzahl_karte, 1), richtig_ort / max(anzahl_ort, 1)
        print(f"Runde {runde + 1}: richtige Karte {karte:.0%}, Ort auf 1 Feld genau {ort_q:.0%}")
        if karte + ort_q > bestes:
            bestes, beste_werte = karte + ort_q, (karte, ort_q)
            torch.save({"netz": netz.state_dict(), "vokabel": len(vokabel) + 2}, ZIEL)
            print("  gespeichert")

    verlauf = json.loads(VERLAUF.read_text()) if VERLAUF.exists() else []
    verlauf.append({"zeit": time.time(), "spiele": len(spiele), "bot": sum(1 for _ in open(BOT)) if BOT.exists() else 0, "karte": beste_werte[0], "ort": beste_werte[1]})
    VERLAUF.write_text(json.dumps(verlauf))

if __name__ == "__main__":
    main()
