import concurrent.futures as cf
import json
import re
import urllib.request
from pathlib import Path
from crki.karten import alle

ZIEL = Path("daten/kartenbilder")
CDN = "https://cdn.royaleapi.com/static/img/cards-150/{}.png"
LISTE = "https://royaleapi.github.io/cr-api-data/json/cards.json"
EXTRA = "archers mini-pekka hog-rider ice-golem ice-spirit fire-spirit electro-spirit the-log goblin-gang skeleton-army minion-horde royal-hogs royal-recruits wall-breakers barbarian-barrel spear-goblins goblin-cage goblin-hut goblin-drill goblin-barrel skeleton-barrel elixir-collector x-bow inferno-tower bomb-tower tombstone furnace barbarian-hut mega-knight golden-knight skeleton-king archer-queen mighty-miner little-prince monk goblinstein boss-bandit rune-giant berserker suspicious-bush goblin-demolisher goblin-machine spirit-empress void goblin-curse vines three-musketeers electro-giant skeleton-dragons mother-witch phoenix battle-healer firecracker royal-delivery giant-snowball dart-goblin elite-barbarians rascals zappies cannon-cart flying-machine magic-archer night-witch ram-rider royal-ghost bandit lumberjack executioner hunter fisherman electro-wizard electro-dragon inferno-dragon baby-dragon ice-wizard dark-prince giant-skeleton lava-hound balloon bowler miner sparky princess prince witch wizard valkyrie musketeer knight giant golem pekka minions bats skeletons goblins barbarians bomber arrows fireball zap rocket lightning poison freeze tornado graveyard earthquake clone mirror rage heal-spirit tesla mortar cannon royal-giant battle-ram elixir-golem mega-minion guards party-rocket".split()


def hole(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
        return r.read()


def laden(schluessel):
    pfad = ZIEL / f"{schluessel}.png"
    if pfad.exists():
        return schluessel
    try:
        pfad.write_bytes(hole(CDN.format(schluessel)))
        return schluessel
    except Exception:
        return None


def main():
    ZIEL.mkdir(parents=True, exist_ok=True)
    namen = set(EXTRA) | {c["key"] for c in json.loads(hole(LISTE))}
    namen |= {re.sub(r"(?<!^)(?=[A-Z])", "-", n).lower() for n in alle()}
    kandidaten = [n + s for n in namen for s in ("", "-ev1", "-hero")]
    with cf.ThreadPoolExecutor(16) as ex:
        da = [k for k in ex.map(laden, kandidaten) if k]
    print(f"{len(da)} Kartenbilder, davon {sum(k.endswith('-ev1') for k in da)} Evos und {sum(k.endswith('-hero') for k in da)} Heros")


if __name__ == "__main__":
    main()
