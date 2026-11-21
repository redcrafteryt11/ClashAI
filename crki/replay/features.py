import json
from pathlib import Path
import numpy as np
from crki.deck import CARDS as DECK, file
from crki.cards import all_cards
from crki.vision.card_names import to_card

COST = {k: all_cards()[to_card(k)[0]].cost for k in DECK}
HISTORY = 16
WIDTH, HEIGHT = 18, 32
TILES = WIDTH * HEIGHT
VOCAB = file("vocab")
GENERAL = 14


def basis(k):
    return k.removesuffix("-ev1").removesuffix("-hero")


def regen(t):
    return 1 / 2.8 if t < 120 else 2 / 2.8 if t < 240 else 3 / 2.8


def elixir_until(moves, side, t, cost):
    e, timestamp = 5.0, 0.0
    for z in moves:
        if z["timestamp"] >= t:
            break
        e = min(10.0, e + (z["timestamp"] - timestamp) * regen(timestamp))
        timestamp = z["timestamp"]
        if z["side"] == side:
            e = max(0.0, e - cost.get(z["card"], 3))
    return min(10.0, e + (t - timestamp) * regen(timestamp))


def in_hand(moves, t):
    own_units = [z["card"] for z in moves if z["side"] == 0 and z["timestamp"] < t]
    locked = set(own_units[-4:])
    return [0.0 if k in locked else 1.0 for k in DECK]


def features(moves, t, vocab, enemy_cost, hand=None, elix_own=None, elix_enemy=None):
    prev = [z for z in moves if z["timestamp"] < t][-HISTORY:]
    events = np.zeros((HISTORY, 6), np.float32)
    cards = np.zeros(HISTORY, np.int64)
    for i, z in enumerate(prev):
        cards[i] = vocab.get(z["card"], 1)
        events[i] = (1, z["side"], z["x"] / WIDTH, z["y"] / HEIGHT, min(t - z["timestamp"], 20) / 20, (t - z["timestamp"]) < 2)
    all_costs = {**COST, **enemy_cost}
    e0 = elixir_until(moves, 0, t, all_costs) if elix_own is None else elix_own
    e1 = elixir_until(moves, 1, t, all_costs) if elix_enemy is None else elix_enemy
    h = in_hand(moves, t) if hand is None else hand
    general = np.array([t / 300, t >= 120, t >= 240, e0 / 10, e1 / 10, len(prev) / HISTORY, *h], np.float32)
    return cards, events, general


def load_vocab():
    return json.loads(VOCAB.read_text())
