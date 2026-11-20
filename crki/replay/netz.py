import torch
from torch import nn
from crki.replay.merkmale import ALLGEMEINE, FELDER, HOG_26

KARTEN = len(HOG_26) + 1


class ReplayGehirn(nn.Module):
    def __init__(self, vokabel_groesse, d=96):
        super().__init__()
        self.karte = nn.Embedding(vokabel_groesse, d)
        self.ereignis = nn.Linear(6, d)
        schicht = nn.TransformerEncoderLayer(d, 4, d * 2, dropout=0.1, batch_first=True)
        self.encoder = nn.TransformerEncoder(schicht, 3)
        self.allgemein = nn.Sequential(nn.Linear(ALLGEMEINE, d), nn.ReLU(), nn.Linear(d, d))
        self.mitte = nn.Sequential(nn.Linear(2 * d, 2 * d), nn.ReLU(), nn.Linear(2 * d, d), nn.ReLU())
        self.wahl = nn.Linear(d, KARTEN)
        self.wahl_einbettung = nn.Embedding(KARTEN, d)
        self.ort = nn.Sequential(nn.Linear(2 * d, 2 * d), nn.ReLU(), nn.Linear(2 * d, FELDER))

    def zustand(self, karten, ereignisse, allgemein):
        x = self.karte(karten) + self.ereignis(ereignisse)
        maske = ereignisse[:, :, 0] == 0
        maske[:, 0] = False
        h = self.encoder(x, src_key_padding_mask=maske)
        gewicht = (~maske).float().unsqueeze(-1)
        h = (h * gewicht).sum(1) / gewicht.sum(1).clamp(min=1)
        return self.mitte(torch.cat([h, self.allgemein(allgemein)], -1))

    def forward(self, karten, ereignisse, allgemein, wahl):
        z = self.zustand(karten, ereignisse, allgemein)
        return self.wahl(z), self.ort(torch.cat([z, self.wahl_einbettung(wahl)], -1))
