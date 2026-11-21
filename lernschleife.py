import json
import shutil
import sys
from crki.deck import NAME, datei
import replay_training

MINDESTENS = 30


def main():
    bot = datei("bot")
    stand = bot.with_suffix(".stand")
    spiele = [json.loads(z) for z in open(bot)] if bot.exists() else []
    alt = int(stand.read_text()) if stand.exists() else 0
    neu = len(spiele) - alt
    letzte = spiele[-20:]
    siege = sum(s["sieg"] is True for s in letzte)
    print(f"Deck {NAME}: {len(spiele)} Bot-Spiele, {neu} neu seit dem letzten Training")
    if letzte:
        print(f"Letzte {len(letzte)} Spiele: {siege} Siege, {sum(s['sieg'] is False for s in letzte)} Niederlagen, {sum(s['sieg'] is None for s in letzte)} unklar")
    if neu < MINDESTENS and "--jetzt" not in sys.argv:
        print(f"Noch {MINDESTENS - neu} Spiele bis zum nächsten Training (oder mit --jetzt sofort)")
        return
    gehirn = datei("gehirn")
    if gehirn.exists():
        shutil.copy(gehirn, gehirn.with_name(gehirn.stem + "_vorher.pt"))
        print(f"Altes Gehirn gesichert als {gehirn.stem}_vorher.pt")
    replay_training.main()
    stand.write_text(str(len(spiele)))


if __name__ == "__main__":
    main()
