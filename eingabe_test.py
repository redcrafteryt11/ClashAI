import sys
import time
import numpy as np
from crki.arena import feld_zu_pixel, slot_pixel
from crki.deck import KARTEN
from crki.emulator.fenster import FensterBild, vollbild
from crki.emulator.maus import Maus
from crki.sehen.hand import HandErkennung, elixier
from crki.sehen.kartennamen import zu_karte

VERSUCHE = int(sys.argv[1]) if len(sys.argv) > 1 else 10
ARTEN = tuple(sys.argv[2:]) or ("drag", "mittel", "schnell", "tippen")


def bereich(roh):
    spalten = np.where(roh.max(axis=(0, 2)) > 20)[0]
    if len(spalten) and 550 <= spalten[-1] + 1 - spalten[0] <= 700:
        return int(spalten[0]), int(spalten[-1]) + 1
    return 656, 1264


def bild_holen(quelle):
    roh = None
    while roh is None:
        roh = quelle.screenshot()
    links, rechts = bereich(roh)
    return vollbild(roh[:, links:rechts]), links, (rechts - links) / 608


def main():
    quelle, maus = FensterBild(), Maus()
    hand = HandErkennung({zu_karte(k)[0] for k in KARTEN})
    print(f"Trainingslager starten. Jede Methode legt {VERSUCHE}x die Karte aus Slot 1 hinter den König.")
    input("Enter zum Start")
    ergebnis = {}
    for art in ARTEN:
        treffer, zeiten = 0, []
        for _ in range(VERSUCHE):
            while True:
                bild, links, f = bild_holen(quelle)
                if elixier(bild) >= 7:
                    break
                time.sleep(0.3)
            vorher = hand.hand(bild)[0][0]
            sx, sy = slot_pixel(0)
            zx, zy = feld_zu_pixel(9.0, 27.5)
            zeiten.append(maus.karte_legen(links + round(sx * f), sy, links + round(zx * f), zy, art))
            time.sleep(0.7)
            nachher = hand.hand(bild_holen(quelle)[0])[0][0]
            treffer += vorher is not None and nachher != vorher
        ergebnis[art] = (treffer, sum(zeiten) / len(zeiten))
        print(f"{art:<8} {treffer}/{VERSUCHE} gelegt, Schnitt {ergebnis[art][1]:.0f} ms")
    beste = min((a for a in ARTEN if ergebnis[a][0] == VERSUCHE), key=lambda a: ergebnis[a][1], default=None)
    if beste:
        print(f"\nSchnellste sichere Methode: {beste}. Standard ist schnell, andere Methode per $env:CRKI_EINGABE=\"{beste}\"")
    else:
        print("\nKeine Methode hat alle Versuche geschafft, bleib bei drag.")


if __name__ == "__main__":
    main()
