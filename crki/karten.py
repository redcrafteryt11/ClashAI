import gzip
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "vorlagen" / "RoyaleFish" / "data_16635" / "card_specs.json.gz"
STOPPEN_PUSH = {"Tornado", "Freeze"}


@dataclass(frozen=True)
class Karte:
    name: str
    kosten: int
    art: str
    evo_zyklen: int | None
    faehigkeit_kosten: int | None
    hp: float = 0
    schaden: float = 0
    trefferzeit: float = 1.0
    anzahl: int = 1
    flaeche: float = 0
    reichweite: float = 0
    tempo: float = 0
    trifft_luft: bool = False
    trifft_boden: bool = True
    nur_gebaeude: bool = False
    fliegt: bool = False
    tags: frozenset = frozenset()

    @property
    def champion(self):
        return self.art == "hero"

    @property
    def zauber(self):
        return self.art == "spell"

    @property
    def gebaeude(self):
        return self.art == "building"

    @property
    def verteidigt(self):
        return not self.zauber or self.name in STOPPEN_PUSH

    @property
    def dps(self):
        return self.schaden * self.anzahl / max(self.trefferzeit, 0.3)

    @property
    def tank(self):
        return "Tank" in self.tags or self.hp * self.anzahl >= 1200

    @property
    def schwarm(self):
        return self.anzahl >= 3 or "Fragile" in self.tags

    @property
    def fern(self):
        return self.reichweite >= 4


def _karte(s, faehigkeiten):
    num, cat = s.get("numeric_features") or {}, s.get("categorical_features") or {}
    tags = frozenset((s["attributes"].get("CardPropertyTags") or "").split(",")) - {""}
    return Karte(
        s["name"], int(s["elixir_cost"]), s["kind"],
        (s["evolution"] or {}).get("cycle_required"),
        next((faehigkeiten[a] for a in s["ability_ids"] if a in faehigkeiten), None),
        hp=num.get("hitpoints") or 0, schaden=num.get("damage") or 0,
        trefferzeit=(num.get("hit_speed_ms") or 1000) / 1000, anzahl=num.get("count") or 1,
        flaeche=num.get("radius_tiles") or 0, reichweite=num.get("range_tiles") or 0,
        tempo=num.get("move_speed") or 0, trifft_luft=bool(cat.get("attacks_air")),
        trifft_boden=cat.get("attacks_ground") is not False, nur_gebaeude=bool(cat.get("target_only_buildings")),
        fliegt="Flying" in tags, tags=tags,
    )


@cache
def alle():
    d = json.load(gzip.open(DATA))
    faehigkeiten = {a["ability_id"]: a["attributes"]["definition"].get("ManaCost") for a in d["abilities"]}
    return {s["name"]: _karte(s, faehigkeiten) for s in d["specs"]}


def karte(name):
    return alle()[name]
