from crki.brain.rules import Unit, State, decide
from crki.world.enemy import Enemy

g = Enemy()
cases = [
    ("Hog comes right", State(5, ["Knight", "Giant", "Arrows", "Musketeer"], g, [Unit("HogRider", 14, 20)])),
    ("Skeletons left", State(6, ["Knight", "Giant", "Arrows", "Fireball"], g, [Unit("Skeletons", 3, 22), Unit("Skeletons", 3.5, 22), Unit("Skeletons", 4, 22.5)])),
    ("Musketeer behind Giant", State(7, ["Fireball", "Giant", "Arrows", "Knight"], g, [Unit("Musketeer", 4, 8), Unit("Giant", 4, 9)])),
    ("Minions coming", State(6, ["Knight", "Minions", "Giant", "Arrows"], g, [Unit("Minions", 5, 19, air=True)])),
    ("Elixir full, nothing happening", State(10, ["Fireball", "Giant", "Arrows", "Knight"], g)),
]
for name, state in cases:
    print(f"{name:<26} -> {decide(state)}")
