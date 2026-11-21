import json
import shutil
import sys
from crki.deck import NAME, file
import replay_training

MINIMUM = 30


def main():
    bot = file("bot")
    count_file = bot.with_suffix(".count")
    games = [json.loads(z) for z in open(bot)] if bot.exists() else []
    old = int(count_file.read_text()) if count_file.exists() else 0
    new = len(games) - old
    recent = games[-20:]
    wins = sum(s["win"] is True for s in recent)
    print(f"Deck {NAME}: {len(games)} bot games, {new} new since the last training")
    if recent:
        print(f"Last {len(recent)} games: {wins} wins, {sum(s['win'] is False for s in recent)} losses, {sum(s['win'] is None for s in recent)} unclear")
    if new < MINIMUM and "--now" not in sys.argv:
        print(f"{MINIMUM - new} more games until the next training (or now with --now)")
        return
    brain = file("brain")
    if brain.exists():
        shutil.copy(brain, brain.with_name(brain.stem + "_before.pt"))
        print(f"Old brain backed up as {brain.stem}_before.pt")
    replay_training.main()
    count_file.write_text(str(len(games)))


if __name__ == "__main__":
    main()
