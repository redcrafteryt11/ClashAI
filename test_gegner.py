from crki.zustand.gegner import Gegner
from crki.gehirn.push import bewerte

g = Gegner()
print("Wir spielen Hog 2.6, der Gegner spielt Golem. Unten stehen nur SEINE Karten.\n")
zuege = ["Golem", "ArcherQueen", "BabyDragon", "Tornado", "Lightning", "Barbarians", "Zap", "Skeletons", "Golem", "BabyDragon"]
for z in zuege:
    g.tick(5)
    g.spielt(z)
    print(f"{z:<12} Elixier ~{g.elixier:.1f}  Hand: {g.hand}  Nicht in Hand: {g.gesperrt}")
print("Gegner-Deck:", g.deck)
print("Champion auf dem Feld:", g.champion_aktiv)
g.faehigkeit("ArcherQueen")
print(f"Queen-Fähigkeit benutzt, Elixier jetzt ~{g.elixier:.1f}")
g.champion_tot()
print("Queen tot, wieder in der Schlange:", g.gesperrt)
print("Als Nächstes kommt:", g.naechste)
for mein in (5, 9):
    b = bewerte(mein, g, "HogRider", 4)
    print(f"Hog mit {mein} Elixier: {'JA' if b.pushen else 'NEIN'} ({b.grund})")
