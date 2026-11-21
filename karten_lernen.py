import ctypes
import time
import cv2
import numpy as np
from crki.deck import KARTEN
from crki.emulator.fenster import FensterBild, vollbild
from crki.sehen.hand import EIGENE, _vorlage
from crki.sehen.kartennamen import lesbar, zu_karte
from crki.sehen.layout import SLOTS, VORLAGE_RAND, VORLAGE_Y

NAMEN = [zu_karte(k)[0] for k in KARTEN]
taste = ctypes.windll.user32.GetAsyncKeyState
STRG, SHIFT = 0x11, 0x10
X, Z, Q = ord("X"), ord("Z"), ord("Q")
FENSTER = "Karten lernen"


def gedrueckt(code):
    return taste(code) & 1


def gehalten(code):
    return taste(code) & 0x8000


def bereich(roh):
    spalten = np.where(roh.max(axis=(0, 2)) > 20)[0]
    if len(spalten) and 550 <= spalten[-1] + 1 - spalten[0] <= 700:
        return int(spalten[0]), int(spalten[-1]) + 1
    return 656, 1264


def speichern(bild, slot, name, form):
    nr = len(list(EIGENE.glob(f"{name}__{form}*.png")))
    datei = EIGENE / (f"{name}__{form}.png" if nr == 0 else f"{name}__{form}_{nr}.png")
    cv2.imwrite(str(datei), _vorlage(bild, slot))
    return datei


def anzeigen(bild, slot, meldung):
    teile = []
    for i, (x0, x1) in enumerate(SLOTS):
        teil = cv2.resize(bild[VORLAGE_Y[0]:VORLAGE_Y[1], x0 + VORLAGE_RAND:x1 - VORLAGE_RAND], None, fx=2, fy=2)
        farbe = (0, 255, 255) if i == slot else (120, 120, 120)
        cv2.rectangle(teil, (0, 0), (teil.shape[1] - 1, teil.shape[0] - 1), farbe, 4 if i == slot else 1)
        cv2.putText(teil, str(i + 1), (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, farbe, 2)
        teile.append(teil)
    oben = np.hstack(teile)
    text = np.zeros((230, oben.shape[1], 3), np.uint8)
    zeilen = [f"{i + 1}: {lesbar(n)}" for i, n in enumerate(NAMEN)]
    for i, z in enumerate(zeilen):
        cv2.putText(text, z, (8 + (i // 4) * 260, 24 + (i % 4) * 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1)
    for i, z in enumerate(("Zahl = normal, Strg+Zahl = Evo, Shift+Zahl = Hero", "X = Slot ueberspringen, Z = letztes loeschen, Q = Ende", meldung)):
        cv2.putText(text, z, (8, 135 + i * 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255) if i < 2 else (0, 255, 255), 1)
    return np.vstack([oben, text])


def main():
    quelle = FensterBild()
    EIGENE.mkdir(parents=True, exist_ok=True)
    for code in [ord(str(i)) for i in range(1, 9)] + [X, Z, Q]:
        gedrueckt(code)
    slot, gespeichert, meldung = 0, [], "Bereit: Karte im gelben Slot benennen"
    cv2.namedWindow(FENSTER)
    while True:
        roh = quelle.screenshot()
        if roh is None:
            time.sleep(0.05)
            continue
        links, rechts = bereich(roh)
        bild = vollbild(roh[:, links:rechts])
        if gedrueckt(Q):
            break
        if gedrueckt(X):
            slot, meldung = (slot + 1) % 4, "uebersprungen"
        if gedrueckt(Z):
            if gespeichert:
                weg = gespeichert.pop()
                weg.unlink(missing_ok=True)
                meldung = f"geloescht: {weg.name}"
        for i in range(len(NAMEN)):
            if gedrueckt(ord(str(i + 1))):
                form = "evo" if gehalten(STRG) else "hero" if gehalten(SHIFT) else ""
                datei = speichern(bild, slot, NAMEN[i], form)
                gespeichert.append(datei)
                meldung = f"Slot {slot + 1}: {lesbar(NAMEN[i])} {form} gespeichert"
                slot = (slot + 1) % 4
        cv2.imshow(FENSTER, anzeigen(bild, slot, meldung))
        cv2.waitKey(30)
    cv2.destroyAllWindows()
    print(f"{len(gespeichert)} Kartenbilder gespeichert in {EIGENE}")


if __name__ == "__main__":
    main()
