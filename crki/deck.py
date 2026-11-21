import os
from pathlib import Path

TEST_DECK = ("Knight", "Archer", "Minions", "Arrows", "Fireball", "Giant", "Musketeer", "MiniPekka")
HOG_26 = ("HogRider", "Musketeer", "Cannon", "IceGolemite", "IceSpirits", "Skeletons", "Log", "Fireball")
MODEL_DIR = Path(__file__).resolve().parents[1] / "data" / "model"
REPLAY_DIR = Path(__file__).resolve().parents[1] / "data" / "replays"

DECKS = {
    "hog26": {
        "cards": ("hog-rider", "musketeer", "cannon", "ice-golem", "ice-spirit", "skeletons", "the-log", "fireball"),
        "wincon": ("hog-rider",),
        "target_spells": ("the-log", "fireball"),
        "required": (),
        "min_matching": 8,
        "classes": ("hog_rider", "musketeer", "cannon", "ice_golem", "ice_spirit", "skeleton", "the_log", "fireball", "knight", "minion"),
        "period": (0, 1795206600000),
    },
    "giant_gy": {
        "cards": ("giant", "witch", "bowler", "graveyard", "giant-snowball", "guards", "tesla", "arrows"),
        "wincon": ("giant", "graveyard"),
        "target_spells": ("arrows", "giant-snowball"),
        "required": ("giant", "graveyard"),
        "min_matching": 6,
        "classes": ("giant", "witch", "bowler", "guard", "tesla", "skeleton", "giant_snowball", "arrows", "graveyard", "knight"),
        "period": (1795206600000, 10 ** 14),
    },
}
NAME = os.environ.get("CRKI_DECK", "giant_gy")
DECK = DECKS[NAME]
CARDS = DECK["cards"]


def file(kind):
    if NAME == "hog26":
        return {"brain": MODEL_DIR / "brain.pt", "vocab": MODEL_DIR / "vocab.json", "replays": REPLAY_DIR / "hog26.jsonl", "own": REPLAY_DIR / "own_hog26.jsonl", "bot": REPLAY_DIR / "bot_hog26.jsonl"}[kind]
    return {"brain": MODEL_DIR / f"brain_{NAME}.pt", "vocab": MODEL_DIR / f"vocab_{NAME}.json", "replays": REPLAY_DIR / f"{NAME}.jsonl", "own": REPLAY_DIR / f"own_{NAME}.jsonl", "bot": REPLAY_DIR / f"bot_{NAME}.jsonl"}[kind]
