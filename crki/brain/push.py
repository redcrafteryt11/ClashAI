from dataclasses import dataclass
from crki.cards import card

UNKNOWN_CHEAPEST = 1


@dataclass(frozen=True)
class Assessment:
    push_now: bool
    reason: str


def cheapest_defense(enemy):
    hand = enemy.possible_hand()
    if hand is None:
        known = [card(k) for k in enemy.deck if k not in enemy.locked and card(k).defended]
        unknown = len(enemy.deck) < 8
        cost = [k.cost for k in known] + ([UNKNOWN_CHEAPEST] if unknown else [])
    else:
        cost = [card(k).cost for k in hand if card(k).defended]
    return min(cost, default=None)


def evaluate(mine, enemy, wincon, runtime):
    cost = card(wincon).cost
    if mine < cost:
        return Assessment(False, "not enough elixir")
    at_arrival = enemy.elixir_in(runtime)
    cheapest = cheapest_defense(enemy)
    if cheapest is None or cheapest > at_arrival:
        return Assessment(True, "enemy cannot defend, damage guaranteed")
    if mine - cost >= at_arrival + 2:
        return Assessment(True, "elixir advantage")
    return Assessment(False, "enemy can defend")
