import ctypes
import os
import threading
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
from crki.gehirn.konter import konter_zug
from crki.gehirn.replay_gehirn import MODELL, ReplayEntscheider
from crki.gehirn.regeln import Lage
from crki.karten import alle
from crki.sehen.einheiten import EinheitenErkennung
from crki.sehen.hand import HandErkennung, elixier
from crki.zustand.beobachter import GegnerBeobachter
from crki.zustand.eigene import EigeneSpur
from crki.zustand.gegner import Gegner
from crki.zustand.gegner_spur import GegnerSpur

F9, F10 = 0x78, 0x79


def falsch(e):
    if e.eigen or e.name not in alle():
        return False
    return alle()[e.name].gebaeude and e.y >= 16.5 and e.name != "GoblinDrill"
taste = ctypes.windll.user32.GetAsyncKeyState
PAUSE = 0.3
FENSTER = "ClashRoyaleKI Bot"
ZUEGE = "daten/debug/zuege"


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
    z = {"aktiv": False, "zug": None, "erkannt": [], "elix": 0.0, "gegner": gegner, "ms": 0, "bild": None, "ende": False}

    def denken():
        letzter, letzter_zug = time.time(), 0.0
        beob, spur, sammler = GegnerBeobachter(z["gegner"]), EigeneSpur(), Sammler()
        gspur, beantwortet = GegnerSpur(), set()
        while not z["ende"]:
            bild = z["bild"]
            if bild is None:
                time.sleep(0.01)
                continue
            t = time.time()
            if z.get("neu"):
                z["gegner"], z["zug"], z["neu"] = Gegner(), None, False
                beob, spur = GegnerBeobachter(z["gegner"]), EigeneSpur()
                gspur, beantwortet = GegnerSpur(), set()
            z["gegner"].tick(t - letzter)
            letzter = t
            karten = handerkennung.hand(bild)
            if sum(k[0] is not None for k in karten) < 2:
                if z.get("kampf"):
                    handerkennung.neues_spiel()
                    if replay:
                        replay.neues_spiel()
                z["erkannt"], z["elix"], z["kampf"] = [], 0.0, False
                time.sleep(0.2)
                continue
            if not z.get("kampf"):
                z["start"] = time.time()
            z["kampf"] = True
            spielzeit = time.time() - z["start"]
            augen.eigene = {k[0] for k in handerkennung.deck}
            z["hand"] = [(k[0] or "?") + (f" ({k[3]})" if k[3] else "") for k in karten]
            roh_erkannt = augen.erkennen(bild)
            sammler.speichern(bild, roh_erkannt)
            z["bilder"] = sammler.anzahl
            erkannt = [t for t in spur.zuordnen(roh_erkannt) if not falsch(t[0])]
            einheiten = [e for e, _, _ in erkannt]
            roh_einheiten = einheiten
            stabil = gspur.update(einheiten)
            einheiten = [e for e in einheiten if e.eigen or e.zauber] + [s.einheit for s in stabil]
            for name, gx, gy in beob.update(erkannt):
                print(lesbar(f"         Gegner spielt {name}, hat jetzt ~{z['gegner'].elixier:.1f} Elixier"))
                if replay:
                    replay.merken(name, gx, gy, spielzeit, False)
            elix = elixier(bild)
            z["erkannt"], z["elix"], z["ms"], z["erkannt_bild"] = erkannt, elix, int((time.time() - t) * 1000), bild
            if z.get("pruefen") and time.time() - z["pruefen"][2] > 0.6:
                karte_alt, elix_alt, _ = z.pop("pruefen")
                if karte_alt in [k[0] for k in karten]:
                    print(lesbar(f"         {karte_alt} wurde nicht gelegt, versuche nochmal"))
                    letzter_zug = 0.0
            if z["aktiv"] and time.time() - letzter_zug > PAUSE:
                lage = Lage(elix, [k[0] for k in karten if k[2]], z["gegner"], einheiten)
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
                if zug and z.get("pruefen") and zug.karte == z["pruefen"][0]:
                    zug = None
                z["zug"] = zug
                if zug:
                    slot = next(i for i, k in enumerate(karten) if k[0] == zug.karte)
                    sx, sy = slot_pixel(slot)
                    zx, zy = feld_zu_pixel(zug.x, zug.y)
                    dauer = maus.karte_legen(links + round(sx * f), sy, links + round(zx * f), zy)
                    letzter_zug = time.time()
                    if zug.karte in alle() and alle()[zug.karte].zauber:
                        z.setdefault("zonen", []).append((zug.x, zug.y, letzter_zug))
                    spur.gelegt(zug.karte, zug.x, zug.y)
                    if replay:
                        replay.merken(zug.karte, zug.x, zug.y, spielzeit, True)
                    z["pruefen"] = (zug.karte, elix, letzter_zug)
                    cv2.imwrite(f"{ZUEGE}/{int(letzter_zug * 1000)}_{zug.karte}.jpg", zeichnen(bild, erkannt, zug, True, z["gegner"], elix))
                    print(lesbar(f"{elix:>4} Elixier | {zug.karte} -> ({zug.x:.1f}, {zug.y:.1f}) | {zug.grund} | {dauer:.0f} ms"))

    threading.Thread(target=denken, daemon=True).start()
    while not gedrueckt(F10):
        if gedrueckt(F9):
            z["aktiv"], z["neu"] = not z["aktiv"], True
            print("Bot", "AN" if z["aktiv"] else "AUS")
        roh = quelle.screenshot()
        if roh is None:
            continue
        links, rechts = bereich(roh, (links, rechts))
        f = (rechts - links) / 608
        bild = vollbild(roh[:, links:rechts])
        z["bild"] = bild
        anzeige = zeichnen(z.get("erkannt_bild", bild) if z.get("kampf") else bild, z["erkannt"], z["zug"], z["aktiv"], z["gegner"], z["elix"])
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
