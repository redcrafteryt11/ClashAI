import time
from crki.arena import feld_zu_pixel, slot_pixel
from crki.emulator.gpg import Emulator
from crki.emulator.maus import Maus

RUNDEN = 5


def main():
    emu = Emulator()
    emu.connect()
    maus = Maus()
    links, f = 656, 608 / 608
    sx, sy = slot_pixel(0)
    zx, zy = feld_zu_pixel(9.0, 27.5)
    a, b = (links + round(sx * f), sy), (links + round(zx * f), zy)
    print("Trainingslager starten, viel Elixier abwarten. Es wird 5x Slot 1 hinter den König gezogen.")
    input("Enter zum Start")
    zeiten = {"Maus (SendInput)": [], "ADB swipe": []}
    for _ in range(RUNDEN):
        zeiten["Maus (SendInput)"].append(maus.karte_legen(*a, *b))
        time.sleep(3)
    for _ in range(RUNDEN):
        t = time.perf_counter()
        emu.drag(*a, *b, ms=60)
        zeiten["ADB swipe"].append((time.perf_counter() - t) * 1000)
        time.sleep(3)
    for name, w in zeiten.items():
        print(f"{name}: Schnitt {sum(w) / len(w):.0f} ms, schnellster {min(w):.0f} ms, langsamster {max(w):.0f} ms")
    print("Schau im Spiel nach, ob bei beiden Methoden alle Karten gelegt wurden.")


if __name__ == "__main__":
    main()
