import os
from pathlib import Path

TEST_DECK = ("Knight", "Archer", "Minions", "Arrows", "Fireball", "Giant", "Musketeer", "MiniPekka")
HOG_26 = ("HogRider", "Musketeer", "Cannon", "IceGolemite", "IceSpirits", "Skeletons", "Log", "Fireball")
MODELL_ORDNER = Path(__file__).resolve().parents[1] / "daten" / "modell"
REPLAY_ORDNER = Path(__file__).resolve().parents[1] / "daten" / "replays"

DECKS = {
    "hog26": {
        "karten": ("hog-rider", "musketeer", "cannon", "ice-golem", "ice-spirit", "skeletons", "the-log", "fireball"),
        "wincon": ("hog-rider",),
        "ziel_zauber": ("the-log", "fireball"),
        "pflicht": (),
        "min_gleich": 8,
        "klassen": ("hog_rider", "musketeer", "cannon", "ice_golem", "ice_spirit", "skeleton", "the_log", "fireball", "knight", "minion"),
        "zeitraum": (0, 1795206600000),
    },
    "giant_gy": {
        "karten": ("giant", "witch", "bowler", "graveyard", "giant-snowball", "guards", "tesla", "arrows"),
        "wincon": ("giant", "graveyard"),
        "ziel_zauber": ("arrows", "giant-snowball"),
        "pflicht": ("giant", "graveyard"),
        "min_gleich": 6,
        "klassen": ("giant", "witch", "bowler", "guard", "tesla", "skeleton", "giant_snowball", "arrows", "graveyard", "knight"),
        "zeitraum": (1795206600000, 10 ** 14),
    },
}
NAME = os.environ.get("CRKI_DECK", "giant_gy")
DECK = DECKS[NAME]
KARTEN = DECK["karten"]


def datei(art):
    if NAME == "hog26":
        return {"gehirn": MODELL_ORDNER / "gehirn.pt", "vokabel": MODELL_ORDNER / "vokabel.json", "replays": REPLAY_ORDNER / "hog26.jsonl", "eigene": REPLAY_ORDNER / "eigene_hog26.jsonl", "bot": REPLAY_ORDNER / "bot_hog26.jsonl"}[art]
    return {"gehirn": MODELL_ORDNER / f"gehirn_{NAME}.pt", "vokabel": MODELL_ORDNER / f"vokabel_{NAME}.json", "replays": REPLAY_ORDNER / f"{NAME}.jsonl", "eigene": REPLAY_ORDNER / f"eigene_{NAME}.jsonl", "bot": REPLAY_ORDNER / f"bot_{NAME}.jsonl"}[art]
