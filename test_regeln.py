from crki.gehirn.regeln import Einheit, Lage, entscheide
from crki.zustand.gegner import Gegner

g = Gegner()
faelle = [
    ("Hog kommt rechts", Lage(5, ["Knight", "Giant", "Arrows", "Musketeer"], g, [Einheit("HogRider", 14, 20)])),
    ("Skelette links", Lage(6, ["Knight", "Giant", "Arrows", "Fireball"], g, [Einheit("Skeletons", 3, 22), Einheit("Skeletons", 3.5, 22), Einheit("Skeletons", 4, 22.5)])),
    ("Musketier hinter Giant", Lage(7, ["Fireball", "Giant", "Arrows", "Knight"], g, [Einheit("Musketeer", 4, 8), Einheit("Giant", 4, 9)])),
    ("Minions kommen", Lage(6, ["Knight", "Minions", "Giant", "Arrows"], g, [Einheit("Minions", 5, 19, luft=True)])),
    ("Elixier voll, nichts los", Lage(10, ["Fireball", "Giant", "Arrows", "Knight"], g)),
]
for name, lage in faelle:
    print(f"{name:<26} -> {entscheide(lage)}")
