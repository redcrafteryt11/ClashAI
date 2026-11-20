import ctypes
import time
import cv2
from crki.datensatz import Sammler
from crki.emulator.fenster import FensterBild
from crki.emulator.gpg import Emulator
from crki.sehen.einheiten import EinheitenErkennung

F8, F10 = 0x77, 0x79
taste = ctypes.windll.user32.GetAsyncKeyState
FENSTER = "Sammeln"


def main():
    emu = Emulator()
    emu.connect()
    links, rechts = emu.spielbereich(emu.screenshot())
    quelle, augen, sammler = FensterBild(), EinheitenErkennung(), Sammler(1.0)
    taste(F8), taste(F10)
    print("F8 = Sammeln an/aus, F10 = beenden. Funktioniert auch bei Replays und TV Royale.")
    an = False
    cv2.namedWindow(FENSTER, cv2.WINDOW_NORMAL)
    while not taste(F10) & 1:
        if taste(F8) & 1:
            an = not an
            print("Sammeln", "AN" if an else "AUS")
        roh = quelle.screenshot()
        if roh is None:
            continue
        bild = cv2.resize(roh[:, links:rechts], (608, 1080))
        erkannt = augen.erkennen(bild)
        if an:
            sammler.speichern(bild, erkannt)
        anzeige = bild.copy()
        for e, box, _ in erkannt:
            cv2.rectangle(anzeige, box[:2], box[2:], (0, 255, 255), 2)
            cv2.putText(anzeige, e.name, (box[0], box[1] - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        cv2.putText(anzeige, f"Sammeln {'AN' if an else 'AUS'}  Bilder: {sammler.anzahl}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if an else (0, 0, 255), 2)
        cv2.imshow(FENSTER, anzeige)
        cv2.waitKey(1)
        time.sleep(0.05)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
