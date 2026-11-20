from crki.gehirn.allgemein import entscheide
from crki.gehirn.regeln import Einheit, Lage
from crki.zustand.gegner import Gegner

g = Gegner()
deck = ["Giant", "Musketeer", "Arrows", "Tesla"]
faelle = [
    ("Hog kommt rechts", Lage(6, deck, g, [Einheit("HogRider", 14, 15)])),
    ("Lakaien kommen", Lage(6, ["Giant", "Musketeer", "Knight", "Tesla"], g, [Einheit("Minions", 5, 16, luft=True)] * 3)),
    ("Skelettarmee", Lage(6, deck, g, [Einheit("SkeletonArmy", 4, 19)] * 5)),
    ("Musketier + Hexe hinten", Lage(7, ["Fireball", "Giant", "Knight", "Tesla"], g, [Einheit("Musketeer", 4, 8), Einheit("Witch", 4.5, 9)])),
    ("Pekka kommt", Lage(7, ["MiniPekka", "Giant", "Knight", "Tesla"], g, [Einheit("Pekka", 4, 16)])),
    ("Elixier voll", Lage(10, deck, g)),
    ("Eigener Riese läuft", Lage(6, ["Musketeer", "Knight", "Arrows", "Tesla"], g, [Einheit("Giant", 3.5, 15, eigen=True)])),
]
for name, lage in faelle:
    print(f"{name:<24} -> {entscheide(lage)}")
