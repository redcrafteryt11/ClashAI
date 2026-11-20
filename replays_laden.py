import json
import urllib.request
from pathlib import Path
import pyarrow.parquet as pq
from crki.deck import DECK, KARTEN, NAME, datei

QUELLE = "https://huggingface.co/datasets/VanguardX101/IL_Replay/resolve/main/{}/part-{:06d}.parquet"
ROH = Path("daten/replays/roh")
ZIEL = datei("replays")
TEILE = 52
GESUCHT = set(KARTEN)
PFLICHT = set(DECK["pflicht"])


def basis(k):
    return k.removesuffix("-ev1").removesuffix("-hero")


def laden(art, i):
    pfad = ROH / art / f"part-{i:06d}.parquet"
    if not pfad.exists():
        pfad.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(QUELLE.format(art, i), pfad)
    return pfad


def main():
    ZIEL.parent.mkdir(parents=True, exist_ok=True)
    spiele = 0
    with open(ZIEL, "w") as aus:
        for i in range(TEILE):
            replays = pq.read_table(laden("replays", i), columns=["replay_tag", "result", "payload_json"]).to_pylist()
            hog = {}
            for r in replays:
                kampf = json.loads(r["payload_json"])["battle"]
                for seite in ("team", "opponent"):
                    deck = kampf[seite]["players"][0]["deck"]
                    karten = {basis(c["card_key"]) for c in deck}
                    gleich = len(karten & GESUCHT)
                    if gleich >= DECK["min_gleich"] and PFLICHT <= karten:
                        sieg = (r["result"] == "victory") == (seite == "team")
                        gegner = "opponent" if seite == "team" else "team"
                        hog[r["replay_tag"]] = {"seite": seite, "sieg": sieg, "deck": [c["card_key"] for c in deck], "gegner_deck": [c["card_key"] for c in kampf[gegner]["players"][0]["deck"]], "gleich": gleich}
            if not hog:
                continue
            aktionen = pq.read_table(laden("actions", i), columns=["replay_tag", "kind", "side", "card_key", "time_seconds", "grid_x", "grid_y"]).to_pylist()
            zuege = {}
            for a in aktionen:
                if a["replay_tag"] in hog:
                    zuege.setdefault(a["replay_tag"], []).append({k: a[k] for k in ("kind", "side", "card_key", "time_seconds", "grid_x", "grid_y")})
            for tag, info in hog.items():
                aus.write(json.dumps({"tag": tag, **info, "zuege": sorted(zuege.get(tag, []), key=lambda z: z["time_seconds"])}) + "\n")
                spiele += 1
            print(f"Teil {i + 1}/{TEILE}: bisher {spiele} Spiele für {NAME}")
    print(f"Fertig: {spiele} Spiele in {ZIEL}")


if __name__ == "__main__":
    main()
