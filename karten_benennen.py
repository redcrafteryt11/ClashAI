import shutil
from pathlib import Path
import cv2
from crki.karten import alle

UNBEKANNT = Path("daten/karten_unbekannt")
EIGENE = Path("daten/karten_eigen")


def fragen():
    namen = sorted(alle())
    while True:
        text = input("Karte (leer = überspringen, x = löschen): ").strip()
        if text in ("", "x"):
            return text
        treffer = [n for n in namen if n.lower() == text.lower()] or [n for n in namen if text.lower() in n.lower()]
        if len(treffer) == 1:
            form = input("  evo / hero / leer: ").strip().lower()
            return f"{treffer[0]}__{form}" if form in ("evo", "hero") else treffer[0]
        print("  passt:", ", ".join(treffer[:25]) or "nichts")


def main():
    EIGENE.mkdir(parents=True, exist_ok=True)
    bilder = sorted(UNBEKANNT.glob("*.png"))
    print(f"{len(bilder)} unbekannte Karten. Namen wie in RoyaleFish, z.B. GoldenKnight, ArcherQueen, Snowball, BlowdartGoblin")
    for p in bilder:
        cv2.imshow("Unbekannte Karte", cv2.resize(cv2.imread(str(p)), None, fx=3, fy=3))
        cv2.waitKey(200)
        antwort = fragen()
        if antwort == "x":
            p.unlink()
        elif antwort:
            ziel = EIGENE / f"{antwort}.png"
            n = 1
            while ziel.exists():
                ziel = EIGENE / f"{antwort}_{n}.png"
                n += 1
            shutil.move(str(p), ziel)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
