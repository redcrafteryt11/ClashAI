import json
import time
import random
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from crki.cards import all_cards
from crki.deck import NAME, file
from crki.replay.features import WIDTH, DECK, HEIGHT, VOCAB, basis, features
from crki.replay.net import CARDS, ReplayBrain
from crki.vision.card_names import to_card

HISTORY = file("brain").with_name(f"history_{NAME}.json")
SOURCE = file("replays")
OWN = file("own")
BOT = file("bot")
WEIGHT_BOT = {True: 1.5, None: 0.6, False: 0.3}
TARGET = file("brain")
WAIT = len(DECK)
WEIGHT_MATCH = {8: 1.0, 7: 0.8, 6: 0.5}
WEIGHT_OWN = 2.0


def normalize(game):
    if game.get("normalized"):
        return game["moves"]
    moves = []
    for z in game["moves"]:
        if z["kind"] != "play_card" or z["grid_x"] is None:
            continue
        own = z["side"] == game["side"]
        gx, gy = z["grid_x"], z["grid_y"]
        if game["side"] == "team":
            x, y = gx + 0.5, 31 - gy + 0.5
        else:
            x, y = 17 - gx + 0.5, gy + 0.5
        moves.append({"card": basis(z["card_key"]), "side": 0 if own else 1, "x": x, "y": y, "timestamp": z["time_seconds"]})
    return moves


def decisions(moves):
    own_units = [z for z in moves if z["side"] == 0 and z["card"] in DECK]
    outcome = []
    for z in own_units:
        tile = min(int(z["y"]), HEIGHT - 1) * WIDTH + min(int(z["x"]), WIDTH - 1)
        outcome.append((z["timestamp"] - 0.05, DECK.index(z["card"]), tile))
    end = moves[-1]["timestamp"] if moves else 0
    t = 3.0
    while t < end:
        if not any(t <= z["timestamp"] < t + 1.0 for z in own_units):
            outcome.append((t, WAIT, 0))
        t += 1.5
    return outcome


class GameData(Dataset):
    def __init__(self, games, vocab, cost):
        self.games, self.vocab, self.cost = games, vocab, cost
        self.index = [(i, *e) for i, s in enumerate(games) for e in decisions(s["moves"])]

    def __len__(self):
        return len(self.index)

    def __getitem__(self, n):
        i, t, pick, tile = self.index[n]
        s = self.games[i]
        cards, events, general = features(s["moves"], t, self.vocab, self.cost)
        return cards, events, general, pick, tile, (1.0 if s["win"] else 0.4) * s["weight"]


def main():
    games = []
    for source, kind in ((SOURCE, "replay"), (OWN, "own"), (BOT, "bot")):
        if not source.exists():
            continue
        with open(source) as d:
            for line in d:
                s = json.loads(line)
                moves = normalize(s)
                if len(moves) > 10:
                    weight = WEIGHT_OWN if kind == "own" else WEIGHT_BOT[s["win"]] if kind == "bot" else WEIGHT_MATCH.get(s.get("matching", 8), 0.5)
                    games.append({"moves": moves, "win": bool(s["win"]) or kind == "bot", "weight": weight})
    print(f"of which {sum(1 for _ in open(BOT)) if BOT.exists() else 0} games by the bot itself")
    print(f"Deck {NAME}: {sum(s['weight'] == WEIGHT_OWN for s in games)} own games")
    names = sorted({z["card"] for s in games for z in s["moves"]})
    vocab = {n: i + 2 for i, n in enumerate(names)}
    VOCAB.parent.mkdir(parents=True, exist_ok=True)
    VOCAB.write_text(json.dumps(vocab))
    cost = {}
    for n in names:
        rf, _ = to_card(n)
        if rf in all_cards():
            cost[n] = all_cards()[rf].cost
    random.Random(0).shuffle(games)
    test = len(games) // 10
    train_set, val_set = GameData(games[test:], vocab, cost), GameData(games[:test], vocab, cost)
    print(f"{len(games)} games, {len(train_set)} training samples, {len(val_set)} test samples")
    gpu = "cuda" if torch.cuda.is_available() else "cpu"
    net = ReplayBrain(len(vocab) + 2).to(gpu)
    opt = torch.optim.AdamW(net.parameters(), lr=3e-4, weight_decay=0.01)
    train_loader = DataLoader(train_set, batch_size=512, shuffle=True, num_workers=6, persistent_workers=True)
    val_loader = DataLoader(val_set, batch_size=1024, num_workers=4)
    best_item, top_values = 0.0, (0.0, 0.0)
    for game_round in range(12):
        net.train()
        for step_i, (k, e, a, w, f, g) in enumerate(train_loader):
            k, e, a, w, f, g = k.to(gpu), e.to(gpu), a.to(gpu), w.to(gpu), f.to(gpu), g.to(gpu).float()
            pick, pos = net(k, e, a, w)
            loss = (torch.nn.functional.cross_entropy(pick, w, reduction="none") * g).mean()
            placed = w != len(DECK)
            if placed.any():
                loss = loss + (torch.nn.functional.cross_entropy(pos[placed], f[placed], reduction="none") * g[placed]).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            if step_i % 500 == 0:
                print(f"  Epoch {game_round + 1}, step {step_i}/{len(train_loader)}, loss {loss.item():.3f}")
        net.eval()
        correct_card = correct_pos = card_count = pos_count = 0
        with torch.no_grad():
            for k, e, a, w, f, g in val_loader:
                k, e, a, w, f = k.to(gpu), e.to(gpu), a.to(gpu), w.to(gpu), f.to(gpu)
                pick, pos = net(k, e, a, w)
                placed = w != len(DECK)
                card_choice = pick[:, :len(DECK)].masked_fill(a[:, 6:14] == 0, -1e9)
                correct_card += (card_choice.argmax(1)[placed] == w[placed]).sum().item()
                card_count += placed.sum().item()
                fx, fy = f % WIDTH, f // WIDTH
                o = pos.argmax(1)
                close = ((o % WIDTH - fx).abs() <= 1) & ((o // WIDTH - fy).abs() <= 1)
                correct_pos += close[placed].sum().item()
                pos_count += placed.sum().item()
        card, pos_q = correct_card / max(card_count, 1), correct_pos / max(pos_count, 1)
        print(f"Epoch {game_round + 1}: correct card {card:.0%}, position within 1 tile {pos_q:.0%}")
        if card + pos_q > best_item:
            best_item, top_values = card + pos_q, (card, pos_q)
            torch.save({"net": net.state_dict(), "vocab": len(vocab) + 2}, TARGET)
            print("  saved")

    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    history.append({"timestamp": time.time(), "games": len(games), "bot": sum(1 for _ in open(BOT)) if BOT.exists() else 0, "card": top_values[0], "pos": top_values[1]})
    HISTORY.write_text(json.dumps(history))

if __name__ == "__main__":
    main()
