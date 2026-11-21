import torch
from torch import nn
from crki.replay.features import GENERAL, DECK, TILES

CARDS = len(DECK) + 1


class ReplayBrain(nn.Module):
    def __init__(self, vocab_size, d=96):
        super().__init__()
        self.card = nn.Embedding(vocab_size, d)
        self.event = nn.Linear(6, d)
        layer = nn.TransformerEncoderLayer(d, 4, d * 2, dropout=0.1, batch_first=True)
        self.encoder = nn.TransformerEncoder(layer, 3)
        self.general = nn.Sequential(nn.Linear(GENERAL, d), nn.ReLU(), nn.Linear(d, d))
        self.center = nn.Sequential(nn.Linear(2 * d, 2 * d), nn.ReLU(), nn.Linear(2 * d, d), nn.ReLU())
        self.pick = nn.Linear(d, CARDS)
        self.pick_embedding = nn.Embedding(CARDS, d)
        self.pos = nn.Sequential(nn.Linear(2 * d, 2 * d), nn.ReLU(), nn.Linear(2 * d, TILES))

    def world(self, cards, events, general):
        x = self.card(cards) + self.event(events)
        mask = events[:, :, 0] == 0
        mask[:, 0] = False
        h = self.encoder(x, src_key_padding_mask=mask)
        weight = (~mask).float().unsqueeze(-1)
        h = (h * weight).sum(1) / weight.sum(1).clamp(min=1)
        return self.center(torch.cat([h, self.general(general)], -1))

    def forward(self, cards, events, general, pick):
        z = self.world(cards, events, general)
        return self.pick(z), self.pos(torch.cat([z, self.pick_embedding(pick)], -1))
