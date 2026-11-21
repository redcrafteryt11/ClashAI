import shutil
from pathlib import Path
import cv2
from crki.cards import all_cards

UNKNOWN = Path("data/cards_unknown")
OWN = Path("data/cards_own")


def ask():
    names = sorted(all_cards())
    while True:
        text = input("Card (empty = skip, x = delete): ").strip()
        if text in ("", "x"):
            return text
        hits = [n for n in names if n.lower() == text.lower()] or [n for n in names if text.lower() in n.lower()]
        if len(hits) == 1:
            form = input("  evo / hero / empty: ").strip().lower()
            return f"{hits[0]}__{form}" if form in ("evo", "hero") else hits[0]
        print("  matches:", ", ".join(hits[:25]) or "nothing")


def main():
    OWN.mkdir(parents=True, exist_ok=True)
    images = sorted(UNKNOWN.glob("*.png"))
    print(f"{len(images)} unknown cards. Names as in RoyaleFish, e.g. GoldenKnight, ArcherQueen, Snowball, BlowdartGoblin")
    for p in images:
        cv2.imshow("Unknown card", cv2.resize(cv2.imread(str(p)), None, fx=3, fy=3))
        cv2.waitKey(200)
        answer = ask()
        if answer == "x":
            p.unlink()
        elif answer:
            goal = OWN / f"{answer}.png"
            n = 1
            while goal.exists():
                goal = OWN / f"{answer}_{n}.png"
                n += 1
            shutil.move(str(p), goal)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
