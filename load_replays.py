import json
import urllib.request
from pathlib import Path
import pyarrow.parquet as pq
from crki.deck import DECK, CARDS, NAME, file

SOURCE = "https://huggingface.co/datasets/VanguardX101/IL_Replay/resolve/main/{}/part-{:06d}.parquet"
RAW = Path("data/replays/raw")
TARGET = file("replays")
PARTS = 52
WANTED = set(CARDS)
REQUIRED = set(DECK["required"])


def basis(k):
    return k.removesuffix("-ev1").removesuffix("-hero")


def load_one(kind, i):
    fpath = RAW / kind / f"part-{i:06d}.parquet"
    if not fpath.exists():
        fpath.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(SOURCE.format(kind, i), fpath)
    return fpath


def main():
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    games = 0
    with open(TARGET, "w") as outp:
        for i in range(PARTS):
            replays = pq.read_table(load_one("replays", i), columns=["replay_tag", "result", "payload_json"]).to_pylist()
            hog = {}
            for r in replays:
                battle = json.loads(r["payload_json"])["battle"]
                for side in ("team", "opponent"):
                    deck = battle[side]["players"][0]["deck"]
                    cards = {basis(c["card_key"]) for c in deck}
                    matching = len(cards & WANTED)
                    if matching >= DECK["min_matching"] and REQUIRED <= cards:
                        win = (r["result"] == "victory") == (side == "team")
                        enemy = "opponent" if side == "team" else "team"
                        hog[r["replay_tag"]] = {"side": side, "win": win, "deck": [c["card_key"] for c in deck], "enemy_deck": [c["card_key"] for c in battle[enemy]["players"][0]["deck"]], "matching": matching}
            if not hog:
                continue
            actions = pq.read_table(load_one("actions", i), columns=["replay_tag", "kind", "side", "card_key", "time_seconds", "grid_x", "grid_y"]).to_pylist()
            moves = {}
            for a in actions:
                if a["replay_tag"] in hog:
                    moves.setdefault(a["replay_tag"], []).append({k: a[k] for k in ("kind", "side", "card_key", "time_seconds", "grid_x", "grid_y")})
            for tag, info in hog.items():
                outp.write(json.dumps({"tag": tag, **info, "moves": sorted(moves.get(tag, []), key=lambda z: z["time_seconds"])}) + "\n")
                games += 1
            print(f"Part {i + 1}/{PARTS}: {games} games for {NAME} so far")
    print(f"Done: {games} games in {TARGET}")


if __name__ == "__main__":
    main()
