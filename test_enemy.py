from crki.world.enemy import Enemy
from crki.brain.push import evaluate

g = Enemy()
print("We play Hog 2.6, the enemy plays Golem. Below are only HIS cards.\n")
moves = ["Golem", "ArcherQueen", "BabyDragon", "Tornado", "Lightning", "Barbarians", "Zap", "Skeletons", "Golem", "BabyDragon"]
for z in moves:
    g.tick(5)
    g.plays(z)
    print(f"{z:<12} Elixir ~{g.elixir:.1f}  Hand: {g.hand}  Not in hand: {g.locked}")
print("Enemy deck:", g.deck)
print("Champion on the field:", g.champion_active)
g.ability("ArcherQueen")
print(f"Queen ability used, elixir now ~{g.elixir:.1f}")
g.champion_dead()
print("Queen dead, back in the queue:", g.locked)
print("Next up:", g.next_one)
for mine in (5, 9):
    b = evaluate(mine, g, "HogRider", 4)
    print(f"Hog with {mine} elixir: {'YES' if b.push_now else 'NO'} ({b.reason})")
