import concurrent.futures as cf
import json
import re
import urllib.request
from pathlib import Path
from crki.cards import all_cards

TARGET = Path("data/card_images")
CDN = "https://cdn.royaleapi.com/static/img/cards-150/{}.png"
LIST = "https://royaleapi.github.io/cr-api-data/json/cards.json"
EXTRA = "archers mini-pekka hog-rider ice-golem ice-spirit fire-spirit electro-spirit the-log goblin-gang skeleton-army minion-horde royal-hogs royal-recruits wall-breakers barbarian-barrel spear-goblins goblin-cage goblin-hut goblin-drill goblin-barrel skeleton-barrel elixir-collector x-bow inferno-tower bomb-tower tombstone furnace barbarian-hut mega-knight golden-knight skeleton-king archer-queen mighty-miner little-prince monk goblinstein boss-bandit rune-giant berserker suspicious-bush goblin-demolisher goblin-machine spirit-empress void goblin-curse vines three-musketeers electro-giant skeleton-dragons mother-witch phoenix battle-healer firecracker royal-delivery giant-snowball dart-goblin elite-barbarians rascals zappies cannon-cart flying-machine magic-archer night-witch ram-rider royal-ghost bandit lumberjack executioner hunter fisherman electro-wizard electro-dragon inferno-dragon baby-dragon ice-wizard dark-prince giant-skeleton lava-hound balloon bowler miner sparky princess prince witch wizard valkyrie musketeer knight giant golem pekka minions bats skeletons goblins barbarians bomber arrows fireball zap rocket lightning poison freeze tornado graveyard earthquake clone mirror rage heal-spirit tesla mortar cannon royal-giant battle-ram elixir-golem mega-minion guards party-rocket".split()


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
        return r.read()


def load_one(keyname):
    fpath = TARGET / f"{keyname}.png"
    if fpath.exists():
        return keyname
    try:
        fpath.write_bytes(fetch(CDN.format(keyname)))
        return keyname
    except Exception:
        return None


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    names = set(EXTRA) | {c["key"] for c in json.loads(fetch(LIST))}
    names |= {re.sub(r"(?<!^)(?=[A-Z])", "-", n).lower() for n in all_cards()}
    candidates = [n + s for n in names for s in ("", "-ev1", "-hero")]
    with cf.ThreadPoolExecutor(16) as ex:
        present = [k for k in ex.map(load_one, candidates) if k]
    print(f"{len(present)} card images, of which {sum(k.endswith('-ev1') for k in present)} evos and {sum(k.endswith('-hero') for k in present)} heroes")


if __name__ == "__main__":
    main()
