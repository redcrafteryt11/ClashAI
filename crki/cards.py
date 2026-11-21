import gzip
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "references" / "RoyaleFish" / "data_16635" / "card_specs.json.gz"
STOP_PUSH = {"Tornado", "Freeze"}


@dataclass(frozen=True)
class Card:
    name: str
    cost: int
    kind: str
    evo_cycles: int | None
    ability_cost: int | None
    hp: float = 0
    damage: float = 0
    hit_time: float = 1.0
    count: int = 1
    splash: float = 0
    reach: float = 0
    speed: float = 0
    hits_air: bool = False
    hits_ground: bool = True
    targets_buildings: bool = False
    flies: bool = False
    tags: frozenset = frozenset()

    @property
    def champion(self):
        return self.kind == "hero"

    @property
    def spell(self):
        return self.kind == "spell"

    @property
    def building(self):
        return self.kind == "building"

    @property
    def defended(self):
        return not self.spell or self.name in STOP_PUSH

    @property
    def dps(self):
        return self.damage * self.count / max(self.hit_time, 0.3)

    @property
    def tank(self):
        return "Tank" in self.tags or self.hp * self.count >= 1200

    @property
    def swarm(self):
        return self.count >= 3 or "Fragile" in self.tags

    @property
    def ranged(self):
        return self.reach >= 4


def _card(s, abilities):
    num, cat = s.get("numeric_features") or {}, s.get("categorical_features") or {}
    tags = frozenset((s["attributes"].get("CardPropertyTags") or "").split(",")) - {""}
    return Card(
        s["name"], int(s["elixir_cost"]), s["kind"],
        (s["evolution"] or {}).get("cycle_required"),
        next((abilities[a] for a in s["ability_ids"] if a in abilities), None),
        hp=num.get("hitpoints") or 0, damage=num.get("damage") or 0,
        hit_time=(num.get("hit_speed_ms") or 1000) / 1000, count=num.get("count") or 1,
        splash=num.get("radius_tiles") or 0, reach=num.get("range_tiles") or 0,
        speed=num.get("move_speed") or 0, hits_air=bool(cat.get("attacks_air")),
        hits_ground=cat.get("attacks_ground") is not False, targets_buildings=bool(cat.get("target_only_buildings")),
        flies="Flying" in tags, tags=tags,
    )


@cache
def all_cards():
    d = json.load(gzip.open(DATA))
    abilities = {a["ability_id"]: a["attributes"]["definition"].get("ManaCost") for a in d["abilities"]}
    return {s["name"]: _card(s, abilities) for s in d["specs"]}


def card(name):
    return all_cards()[name]
