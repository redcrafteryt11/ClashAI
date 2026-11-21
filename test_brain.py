from crki.brain.general import decide
from crki.brain.rules import Unit, State
from crki.world.enemy import Enemy

g = Enemy()
deck = ["Giant", "Musketeer", "Arrows", "Tesla"]
cases = [
    ("Hog comes right", State(6, deck, g, [Unit("HogRider", 14, 15)])),
    ("Minions coming", State(6, ["Giant", "Musketeer", "Knight", "Tesla"], g, [Unit("Minions", 5, 16, air=True)] * 3)),
    ("Skeleton army", State(6, deck, g, [Unit("SkeletonArmy", 4, 19)] * 5)),
    ("Musketeer + Witch in back", State(7, ["Fireball", "Giant", "Knight", "Tesla"], g, [Unit("Musketeer", 4, 8), Unit("Witch", 4.5, 9)])),
    ("Pekka coming", State(7, ["MiniPekka", "Giant", "Knight", "Tesla"], g, [Unit("Pekka", 4, 16)])),
    ("Elixir full", State(10, deck, g)),
    ("Own giant walking", State(6, ["Musketeer", "Knight", "Arrows", "Tesla"], g, [Unit("Giant", 3.5, 15, own=True)])),
]
for name, state in cases:
    print(f"{name:<24} -> {decide(state)}")
