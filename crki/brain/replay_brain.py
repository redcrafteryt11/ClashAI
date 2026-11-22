import time
from dataclasses import replace
from pathlib import Path
import torch

torch.set_num_threads(2)
from crki.brain.rules import GRAVEYARD_LEFT, GRAVEYARD_RIGHT, Move, clamp_place
from crki.cards import all_cards
from crki.deck import DECK as DECK_INFO, file
from crki.replay.features import WIDTH, DECK, COST, features, load_vocab
from crki.replay.net import ReplayBrain
from crki.vision.card_names import readable, to_card
from crki.timings import time_to_effect

MODEL = file("brain")
WINCON = set(DECK_INFO["wincon"])
TARGET_SPELLS = set(DECK_INFO["target_spells"])
PLAY_FROM = 0.4
FULL = 8.5




def _enemies(state, lead=0.0):
    foes = [e for e in state.units if not e.own and e.name in all_cards() and not all_cards()[e.name].spell and not all_cards()[e.name].building]
    return [replace(e, y=min(e.y + min(all_cards()[e.name].speed / 60 * lead, 3.0), 31.0)) if e.y >= 10 else e for e in foes]


def goal(card, state):
    foes = _enemies(state, time_to_effect(to_card(card)[0]))
    if card == "the-log":
        ground = [e for e in foes if not e.air and e.y >= 12]
        if not ground:
            return None
        e = max(ground, key=lambda e: e.y)
        return e.x, min(e.y + 1.5, 31.0)
    if card in ("arrows", "giant-snowball"):
        radius = 16.0 if card == "arrows" else 6.25
        top, worth = None, 0
        for e in foes:
            close = []
            for f in foes:
                if (f.x - e.x) ** 2 + (f.y - e.y) ** 2 <= radius and all(abs(f.x - g.x) + abs(f.y - g.y) > 0.8 for g in close):
                    close.append(f)
            w = sum(all_cards()[f.name].cost for f in close)
            swarm = sum(all_cards()[f.name].swarm for f in close)
            if (swarm >= 2 or len(close) >= 3 or len(close) >= 2 and w >= 6) and w > worth:
                top, worth = (sum(f.x for f in close) / len(close), sum(f.y for f in close) / len(close)), w
        return top
    if card == "fireball":
        top, worth = None, 0
        for e in foes:
            close = [f for f in foes if (f.x - e.x) ** 2 + (f.y - e.y) ** 2 <= 6.25]
            w = sum(all_cards()[f.name].cost for f in close)
            support = any(4 <= all_cards()[f.name].cost <= 5 and all_cards()[f.name].ranged for f in close)
            if (len(close) >= 2 and w >= 5 or support) and w > worth:
                top, worth = (sum(f.x for f in close) / len(close), sum(f.y for f in close) / len(close)), w
        return top
    return True


class ReplayDecider:
    def __init__(self):
        data = torch.load(MODEL, map_location="cpu")
        self.net = ReplayBrain(data["vocab"])
        self.net.load_state_dict(data["net"])
        self.net.eval()
        self.vocab = load_vocab()
        self.to_key = {}
        self.cost = {}
        for k in self.vocab:
            rf, _ = to_card(k)
            if rf:
                self.to_key.setdefault(rf, k)
                if rf in all_cards():
                    self.cost[k] = all_cards()[rf].cost
        self.new_game()

    def new_game(self):
        self.memo = None
        self.moves = []
        self.last_info = 0

    def remember(self, name, x, y, timestamp, own):
        keyname = self.to_key.get(name)
        if keyname:
            self.moves.append({"card": keyname, "side": 0 if own else 1, "x": x, "y": y, "timestamp": timestamp})

    def decide(self, state, timestamp, offense=True):
        keyname = (len(self.moves), tuple(sorted(state.hand)), int(state.elixir * 2), offense, len([e for e in state.units if not e.own]))
        if self.memo and self.memo[0] == keyname and time.time() - self.memo[1] < 0.25:
            return self.memo[2]
        move = self._decide(state, timestamp, offense)
        self.memo = (keyname, time.time(), move)
        return move

    def _decide(self, state, timestamp, offense=True):
        playable = {self.to_key.get(n) for n in state.hand}
        hand = [1.0 if k in playable else 0.0 for k in DECK]
        cards, events, general = features(self.moves, timestamp, self.vocab, self.cost, hand, state.elixir, state.enemy.elixir)
        k, e, a = (torch.from_numpy(v).unsqueeze(0) for v in (cards, events, general))
        with torch.no_grad():
            z = self.net.world(k, e, a)
            pick = self.net.pick(z)[0]
            forced = 1 - float(torch.softmax(pick, 0)[len(DECK)]) < PLAY_FROM
            for i, card in enumerate(DECK):
                if forced and (all_cards()[to_card(card)[0]].spell or all_cards()[to_card(card)[0]].building):
                    pick[i] = -1e9
                if card not in playable or COST[card] > state.elixir + 0.2 or (not offense and card in WINCON) or goal(card, state) is None:
                    pick[i] = -1e9
            p = torch.softmax(pick, 0)
            wait_s = float(p[len(DECK)])
            top = int(p[: len(DECK)].argmax())
            if pick[top] < -1e8:
                return None
            info = ", ".join(f"{to_card(k)[0]} {float(p[i]):.0%}" for i, k in enumerate(DECK) if k in playable)
            if 1 - wait_s < PLAY_FROM and state.elixir < FULL:
                if time.time() - self.last_info > 3:
                    self.last_info = time.time()
                    print(readable(f"         waits ({wait_s:.0%}), {info} | detected: {state.hand}"))
                return None
            pos = self.net.pos(torch.cat([z, self.net.pick_embedding(torch.tensor([top]))], -1))[0]
        card = DECK[top]
        name, _ = to_card(card)
        spell = all_cards()[name].spell
        if not spell:
            pos[: 17 * WIDTH] = -1e9
        if card == "graveyard":
            pos[15 * WIDTH:] = -1e9
        tile = int(pos.argmax())
        x, y = tile % WIDTH + 0.5, tile // WIDTH + 0.5
        if card == "graveyard":
            x, y = GRAVEYARD_LEFT if x < 9 else GRAVEYARD_RIGHT
        elif card in TARGET_SPELLS:
            x, y = goal(card, state)
        elif card == "hog-rider":
            x, y = (3.5 if x < 9 else 14.5), 17.5
        if not spell:
            x, y = min(max(x, 1.5), 16.5), min(y, 28.0)
        return Move(name, *clamp_place(x, y, spell), f"Replay, wait {wait_s:.0%} | {info}")
