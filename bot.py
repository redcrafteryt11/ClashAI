import ctypes
from collections import Counter
import os
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import cv2
import numpy as np
from crki.arena import feld_zu_pixel, slot_pixel
from crki.datensatz import Sammler
from crki.deck import KARTEN as DECK_KARTEN, NAME as DECK_NAME
from crki.sehen.kartennamen import lesbar, zu_karte
from crki.emulator.fenster import GERAET, FensterBild, vollbild
from crki.emulator.gpg import Emulator
from crki.emulator.maus import Maus
from crki.gehirn.allgemein import entscheide, verteidigen
from crki.gehirn.konter import friedhof_reserviert, giant_gelegt, konter_zug
from crki.gehirn.zauber import pruefen as zauber_pruefen
from crki.gehirn.replay_gehirn import MODELL, ReplayEntscheider
from crki.gehirn.regeln import Lage
from crki.karten import alle
from crki.lernen import ergebnis, speichern
from crki.messung import Messung
from crki.zeiten import protokollieren
from crki.zustand.bedrohung import Bedrohungen
from crki.sehen.einheiten import EinheitenErkennung
from crki.sehen.hand import HandErkennung, elixier
from crki.zustand.beobachter import GegnerBeobachter
from crki.zustand.eigene import EigeneSpur
from crki.zustand.gegner import Gegner
from crki.zustand.gegner_spur import GegnerSpur

F9, F10 = 0x78, 0x79


def turm_balken(bild):
    werte = []
    for x0, x1 in ((100, 195), (415, 510)):
        a = bild[138:162, x0:x1].astype(int)
        werte.append(int(((a[:, :, 2] > 170) & (a[:, :, 1] < 90) & (a[:, :, 0] < 110)).sum()))
    return werte


def falsch(e):
    if e.eigen or e.name not in alle():
        return False
    if e.y < 3.0 or any(x0 <= e.x <= x1 and (3.0 <= e.y <= 7.5 or 21.0 <= e.y <= 25.0) for x0, x1 in ((1.5, 6.0), (12.0, 16.5))) or 6.5 <= e.x <= 11.5 and e.y >= 25.0:
        return True
    return alle()[e.name].gebaeude and e.y >= 16.5 and e.name != "GoblinDrill"
taste = ctypes.windll.user32.GetAsyncKeyState
PAUSE = 0.15
MAX_ALTER = 0.15
MAX_ALTER_AKTION = 0.4
FENSTER = "ClashRoyaleKI Bot"
ZUEGE = "daten/debug/zuege"
NACHWUCHS = {"Skeletons", "Goblins", "SpearGoblins", "Bats", "FireSpirits", "Barbarians", "AngryBarbarians"}


def bereich(roh, alt):
    spalten = np.where(roh.max(axis=(0, 2)) > 20)[0]
    if len(spalten) and 550 <= spalten[-1] + 1 - spalten[0] <= 700:
        return int(spalten[0]), int(spalten[-1]) + 1
    return alt


def unsichtbar_fuer_aufnahme(titel):
    hwnd = ctypes.windll.user32.FindWindowW(None, titel)
    return bool(hwnd) and bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x11))


def gedrueckt(code):
    return taste(code) & 1


def zeichnen(bild, erkannt, zug, aktiv, gegner, elix):
    anzeige = bild.copy()
    for e, box, _ in erkannt:
        farbe = (255, 120, 0) if e.eigen else (0, 0, 255)
        cv2.rectangle(anzeige, box[:2], box[2:], farbe, 2)
        cv2.putText(anzeige, e.name, (box[0], box[1] - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, farbe, 1)
    if zug:
        cv2.circle(anzeige, feld_zu_pixel(zug.x, zug.y), 12, (0, 255, 255), 3)
        cv2.putText(anzeige, zug.karte, (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.putText(anzeige, f"Bot {'AN' if aktiv else 'AUS'}  Elixier {elix}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if aktiv else (0, 0, 255), 2)
    cv2.putText(anzeige, f"Gegner ~{gegner.elixier:.1f}  Hand: {gegner.hand or '?'}", (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    return anzeige


def main():
    emu = Emulator()
    emu.connect()
    quelle = FensterBild()
    maus = Maus()
    links, rechts = 656, 1264
    f = (rechts - links) / 608
    handerkennung, augen = HandErkennung({zu_karte(k)[0] for k in DECK_KARTEN}), EinheitenErkennung()
    replay = ReplayEntscheider() if MODELL.exists() else None
    print('Gehirn:', f'Replay-Gehirn ({DECK_NAME})' if replay else 'Regeln')
    gegner = Gegner()
    os.makedirs(ZUEGE, exist_ok=True)
    gedrueckt(F9), gedrueckt(F10)
    print("F9 = Bot an/aus, F10 = beenden")
    cv2.namedWindow(FENSTER, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
    z = {"aktiv": False, "zug": None, "erkannt": [], "elix": 0.0, "gegner": gegner, "ms": 0, "bild": None, "ende": False, "aktion": None, "erledigt": [], "nr": 0, "karten_jetzt": [], "ziele": {}, "bedrohungen": Bedrohungen(), "links": links, "f": f}
    messung = Messung()

    def handeln():
        while not z["ende"]:
            a = z["aktion"]
            if not a:
                time.sleep(0.003)
                continue
            zug = a["zug"]
            alter = time.time() - a["bild_zeit"]
            ziele = z["ziele"]
            if alter > MAX_ALTER_AKTION or zug.karte not in z["karten_jetzt"] or (zug.ziel >= 0 and zug.ziel not in ziele):
                if zug.ziel >= 0:
                    z["bedrohungen"].freigeben(zug.ziel)
                messung.eintragen("verworfen", alter * 1000)
                z["aktion"] = None
                continue
            slot = z["karten_jetzt"].index(zug.karte)
            sx, sy = slot_pixel(slot)
            zx, zy = feld_zu_pixel(zug.x, zug.y)
            dauer = maus.karte_legen(z["links"] + round(sx * z["f"]), sy, z["links"] + round(zx * z["f"]), zy)
            messung.eintragen("eingabe", dauer)
            messung.eintragen("bild_bis_karte", (time.time() - a["bild_zeit"]) * 1000)
            reaktion = f" | Reaktion {1000 * (time.time() - ziele[zug.ziel]):.0f} ms" if zug.ziel in ziele else ""
            z["pruefen"] = (zug.karte, a["elix"], time.time())
            z["aktion_ende"] = time.time()
            z["erledigt"].append((zug, time.time(), a))
            if zug.karte == "Giant":
                giant_gelegt(zug.x, zug.y)
            z["aktion"] = None
            print(lesbar(f"{a['elix']:>4} Elixier | {zug.karte} -> ({zug.x:.1f}, {zug.y:.1f}) | {zug.grund} | {dauer:.0f} ms{reaktion}"))

    def denken():
        letzter, letzter_zug = time.time(), 0.0
        beob, spur, sammler = GegnerBeobachter(z["gegner"]), EigeneSpur(), Sammler()
        gspur, beantwortet = GegnerSpur(), z["bedrohungen"]
        letzte_nr = -1
        helfer = ThreadPoolExecutor(max_workers=1)
        warte_auf = []
        while not z["ende"]:
            bild, bild_zeit, bild_nr = z["bild"], z.get("bild_zeit", 0.0), z["nr"]
            if bild is None or bild_nr == letzte_nr:
                time.sleep(0.003)
                continue
            letzte_nr = bild_nr
            t = time.time()
            if z.get("neu"):
                z["gegner"], z["zug"], z["neu"] = Gegner(), None, False
                beob, spur = GegnerBeobachter(z["gegner"]), EigeneSpur()
                gspur, z["bedrohungen"] = GegnerSpur(), Bedrohungen()
                beantwortet = z["bedrohungen"]
            while z["erledigt"]:
                zug, wann, a = z["erledigt"].pop(0)
                letzter_zug = wann
                if zug.karte in alle() and alle()[zug.karte].zauber:
                    z.setdefault("zonen", []).append((zug.x, zug.y, wann))
                spur.gelegt(zug.karte, zug.x, zug.y)
                if replay:
                    replay.merken(zug.karte, zug.x, zug.y, a["spielzeit"], True)
                z["pruefen"] = (zug.karte, a["elix"], wann)
                warte_auf.append((zug.karte, zug.x, zug.y, wann))
                cv2.imwrite(f"{ZUEGE}/{int(wann * 1000)}_{zug.karte}.jpg", zeichnen(a["bild"], a["erkannt"], zug, True, z["gegner"], a["elix"]))
            z["gegner"].tick(t - letzter)
            letzter = t
            t0 = time.time()
            zukunft = helfer.submit(handerkennung.hand, bild)
            roh_vorab = augen.erkennen(bild) if z.get("kampf") else None
            if roh_vorab is not None:
                messung.eintragen("truppen", (time.time() - t0) * 1000)
            karten = zukunft.result()
            z["karten_jetzt"] = [k[0] for k in karten]
            messung.eintragen("hand_und_truppen", (time.time() - t0) * 1000)
            if sum(k[0] is not None for k in karten) < 2:
                if z.get("kampf"):
                    z.setdefault("weg", time.time())
                    if time.time() - z["weg"] < 3:
                        time.sleep(0.05)
                        continue
                    handerkennung.neues_spiel()
                    z["turm_weg"], z["turm_leer"] = [False, False], [0.0, 0.0]
                    z["gegner_karten"] = Counter()
                    if replay:
                        z["auswerten"] = (list(replay.zuege), time.time())
                        replay.neues_spiel()
                if z.get("auswerten"):
                    zuege, seit = z["auswerten"]
                    sieg = ergebnis(bild)
                    if sieg is not None or time.time() - seit > 15:
                        z.pop("auswerten")
                        if speichern(zuege, sieg, bild):
                            print(f"Spiel gespeichert: {'Sieg' if sieg else 'Niederlage' if sieg is False else 'Ergebnis unklar'}, {sum(x['seite'] == 0 for x in zuege)} eigene Züge")
                z["erkannt"], z["elix"], z["kampf"] = [], 0.0, False
                time.sleep(0.2)
                continue
            z.pop("weg", None)
            if not z.get("kampf"):
                z["start"] = time.time()
            z["kampf"] = True
            spielzeit = time.time() - z["start"]
            augen.eigene = {k[0] for k in handerkennung.deck}
            z["hand"] = [(k[0] or "?") + (f" ({k[3]})" if k[3] else "") for k in karten]
            roh_erkannt = roh_vorab if roh_vorab is not None else augen.erkennen(bild)
            t0 = time.time()
            sammler.speichern(bild, roh_erkannt)
            z["bilder"] = sammler.anzahl
            erkannt = [t for t in spur.zuordnen(roh_erkannt) if not falsch(t[0])]
            gk = z.setdefault("gegner_karten", Counter())
            if sum(gk.values()) >= 12 and len(gk) > 8:
                deck = {n for n, _ in gk.most_common(8)} | NACHWUCHS
                erkannt = [t for t in erkannt if t[0].eigen or t[0].zauber or t[0].name in deck or t[2] >= 0.9]
            einheiten = [e for e, _, _ in erkannt]
            roh_einheiten = einheiten
            stabil = gspur.update(einheiten, [c for _, _, c in erkannt])
            z["ziele"] = {s.id: s.erstes for s in stabil}
            for w in list(warte_auf):
                karte, wx, wy, wann = w
                if time.time() - wann > 3.0:
                    warte_auf.remove(w)
                elif any(e.eigen and e.name == karte and abs(e.x - wx) < 3 and abs(e.y - wy) < 3 for e in einheiten):
                    protokollieren(karte, bild_zeit - wann, ((wx - 9.0) ** 2 + (wy - 29.0) ** 2) ** 0.5)
                    warte_auf.remove(w)
            einheiten = [e for e in einheiten if e.eigen or e.zauber] + [s.einheit for s in stabil]
            for name, gx, gy in beob.update(erkannt):
                print(lesbar(f"         Gegner spielt {name}, hat jetzt ~{z['gegner'].elixier:.1f} Elixier"))
                gk[name] += 1
                if replay:
                    replay.merken(name, gx, gy, spielzeit, False)
            elix = elixier(bild)
            messung.eintragen("tracking", (time.time() - t0) * 1000)
            z["erkannt"], z["elix"], z["ms"], z["erkannt_bild"] = erkannt, elix, int((time.time() - t) * 1000), bild
            if z.get("pruefen") and time.time() - z["pruefen"][2] > 0.6:
                karte_alt, elix_alt, _ = z.pop("pruefen")
                if karte_alt in [k[0] for k in karten]:
                    print(lesbar(f"         {karte_alt} wurde nicht gelegt, versuche nochmal"))
                    letzter_zug = 0.0
            dauer_ms = (time.time() - t) * 1000
            messung.eintragen("durchlauf", dauer_ms)
            messung.eintragen("bildalter", (time.time() - bild_zeit) * 1000)
            if text := messung.bericht():
                print(text)
            if z["aktiv"] and not z["aktion"] and not z["erledigt"] and bild_zeit > z.get("aktion_ende", 0.0) + PAUSE and time.time() - bild_zeit < MAX_ALTER + dauer_ms / 1000:
                t0 = time.time()
                weg, leer = z.setdefault("turm_weg", [False, False]), z.setdefault("turm_leer", [0.0, 0.0])
                for i, w in enumerate(turm_balken(bild)):
                    if w >= 15:
                        leer[i] = 0.0
                    elif not leer[i]:
                        leer[i] = bild_zeit
                    elif bild_zeit - leer[i] > 3.0:
                        weg[i] = True
                lage = Lage(elix, [k[0] for k in karten if k[2]], z["gegner"], einheiten, 0 if weg[0] else 1, 0 if weg[1] else 1)
                zug = konter_zug(lage, stabil, beantwortet, roh_einheiten)
                if zug:
                    pass
                elif replay:
                    gefahr = any(not e.eigen and e.name in alle() and alle()[e.name].nur_gebaeude and e.y >= 12 for e in einheiten)
                    notfall = verteidigen(lage)
                    drueben = any(not e.eigen and e.y >= 17 for e in einheiten)
                    zug = notfall if notfall and (gefahr or drueben) else replay.entscheide(lage, spielzeit, angriff=not gefahr)
                else:
                    zug = entscheide(lage)
                if zug and zug.grund.startswith("Replay") and zug.karte == "Graveyard":
                    zug = None
                if zug and zug.grund.startswith("Replay") and zug.karte not in ("Graveyard", "Giant") and friedhof_reserviert(lage) and lage.elixier - alle()[zug.karte].kosten < 5:
                    zug = None
                zug = zauber_pruefen(zug, einheiten)
                zonen = [q for q in z.get("zonen", []) if time.time() - q[2] < 2.5]
                z["zonen"] = zonen
                if zug and zug.karte in alle() and alle()[zug.karte].zauber and any(abs(zug.x - qx) < 3.5 and abs(zug.y - qy) < 3.5 for qx, qy, _ in zonen):
                    zug = None
                if zug and z.get("pruefen") and zug.karte == z["pruefen"][0]:
                    zug = None
                messung.eintragen("entscheidung", (time.time() - t0) * 1000)
                z["zug"] = zug
                if zug:
                    letzter_zug = time.time()
                    z["aktion"] = {"zug": zug, "bild_zeit": bild_zeit, "elix": elix, "spielzeit": spielzeit, "bild": bild, "erkannt": erkannt}

    threading.Thread(target=denken, daemon=True).start()
    threading.Thread(target=handeln, daemon=True).start()
    while not gedrueckt(F10):
        if gedrueckt(F9):
            z["aktiv"], z["neu"] = not z["aktiv"], True
            print("Bot", "AN" if z["aktiv"] else "AUS")
        t0 = time.time()
        roh = quelle.screenshot()
        if roh is None:
            continue
        messung.eintragen("aufnahme", (time.time() - t0) * 1000)
        links, rechts = bereich(roh, (links, rechts))
        f = (rechts - links) / 608
        z["links"], z["f"] = links, f
        bild = vollbild(roh[:, links:rechts])
        z["bild"], z["bild_zeit"], z["nr"] = bild, time.time(), z["nr"] + 1
        anzeige = zeichnen(z.get("erkannt_bild", bild) if z.get("kampf") and os.environ.get("CRKI_ANZEIGE") == "genau" else bild, z["erkannt"], z["zug"], z["aktiv"], z["gegner"], z["elix"])
        cv2.putText(anzeige, "Hand: " + ", ".join(z.get("hand", [])), (10, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
        cv2.putText(anzeige, f"{'Kampf' if z.get('kampf') else 'kein Kampf'}  Denken: {z['ms']} ms  Bilder: {z.get('bilder', 0)}", (10, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.imshow(FENSTER, anzeige)
        cv2.waitKey(1)
        if not z.get("versteckt"):
            z["versteckt"] = unsichtbar_fuer_aufnahme(FENSTER)
            if z["versteckt"]:
                cv2.resizeWindow(FENSTER, 405, 720)
                print("Bot-Fenster ist für die Aufnahme unsichtbar")
    z["ende"] = True
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
