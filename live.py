import ctypes
import os
import time
import cv2
from crki.emulator.gpg import Emulator
from crki.emulator.fenster import FensterBild
from crki.sehen.hand import HandErkennung, elixier

FENSTER = "ClashRoyaleKI Live"
F8, F10 = 0x77, 0x79
taste = ctypes.windll.user32.GetAsyncKeyState


def gedrueckt(code):
    return taste(code) & 1


def main():
    emu = Emulator()
    emu.connect()
    quelle = FensterBild()
    links, rechts = emu.spielbereich(emu.screenshot())
    os.makedirs("daten/screenshots", exist_ok=True)
    gedrueckt(F8), gedrueckt(F10)
    print("F8 = Bild speichern, F10 = beenden (geht auch, wenn du gerade im Emulator spielst)")
    cv2.namedWindow(FENSTER, cv2.WINDOW_NORMAL)
    bilder, start, fps, gespeichert = 0, time.time(), 0.0, 0
    vl, zaehler, erkannt, elix = HandErkennung(), 0, [], 0.0
    while True:
        roh = quelle.screenshot()
        if roh is None:
            continue
        bild = cv2.resize(roh[:, links:rechts], (608, 1080))
        bilder += 1
        if time.time() - start >= 1:
            fps, bilder, start = bilder / (time.time() - start), 0, time.time()
        if gedrueckt(F8):
            pfad = f"daten/screenshots/{int(time.time() * 1000)}.png"
            cv2.imwrite(pfad, roh)
            gespeichert += 1
            print("Gespeichert:", pfad)
        if zaehler % 3 == 0:
            erkannt, elix = vl.hand(bild), elixier(bild)
        zaehler += 1
        anzeige = bild.copy()
        cv2.putText(anzeige, f"{fps:.0f} Bilder/s  gespeichert: {gespeichert}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(anzeige, f"Elixier: {elix}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)
        for i, (name, wert, ok, form) in enumerate(erkannt):
            farbe = (0, 255, 0) if ok else (0, 0, 255)
            cv2.putText(anzeige, f"{i + 1}: {name or '?'} {wert:.2f}", (10, 95 + i * 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, farbe, 2)
        cv2.imshow(FENSTER, anzeige)
        cv2.waitKey(1)
        if gedrueckt(F10):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
