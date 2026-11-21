import os
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as ort
from crki.arena import pixel_zu_feld
from crki.gehirn.regeln import Einheit
from crki.sehen.klassen import KLASSEN
from crki.sehen.klassen_neu import NAMEN, ROH_INFO

MODELLE = Path(__file__).resolve().parents[2] / "vorlagen" / "ClashRoyaleBuildABot" / "clashroyalebuildabot" / "models"
EIGENES = Path(__file__).resolve().parents[2] / "daten" / "modell" / "einheiten.onnx"
SEITE_BATCH = Path(__file__).resolve().parents[2] / "daten" / "modell" / "side_batch.onnx"
REIHENFOLGE = ("TensorrtExecutionProvider", "CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider")
BREITE, HOEHE = 608, 1080
Y_START, Y_ENDE = 0.05, 0.80
MIN_SICHER = 0.35
TURM_ZONEN = ((1.0, 5.0, 6.0, 11.0), (12.0, 5.0, 17.0, 11.0), (6.0, 0.0, 12.0, 6.0), (1.0, 21.0, 6.0, 27.0), (12.0, 21.0, 17.0, 27.0), (6.0, 26.0, 12.0, 32.0))
IGNORIEREN = {"giant_snowball", "royal_guardian"}


def _im_turm(x, y):
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in TURM_ZONEN)


def _sitzung(pfad, nur_cpu=False):
    wunsch = os.environ.get("CRKI_PROVIDER")
    reihe = (wunsch, "CPUExecutionProvider") if wunsch else REIHENFOLGE
    anbieter = ["CPUExecutionProvider"] if nur_cpu else [p for p in reihe if p in ort.get_available_providers()]
    s = ort.InferenceSession(str(pfad), providers=anbieter)
    print(f"{Path(pfad).name} läuft auf: {s.get_providers()[0]}")
    return s, s.get_inputs()[0].name, s.get_outputs()[0].name


class EinheitenErkennung:
    def __init__(self, eigene_karten=()):
        self.eigenes = EIGENES.exists()
        self.netz, self.ein, self.aus = _sitzung(EIGENES if self.eigenes else MODELLE / "units_M_480x352.onnx")
        self.seite, self.seite_ein, self.seite_aus = _sitzung(SEITE_BATCH if SEITE_BATCH.exists() else MODELLE / "side.onnx", nur_cpu=True)
        self.batch = SEITE_BATCH.exists()
        self.typ = np.float16 if "float16" in self.netz.get_inputs()[0].type else np.float32
        self.mh, self.mw = self.netz.get_inputs()[0].shape[2:]
        self.eigene = set(eigene_karten)

    def _vorbereiten(self, rgb):
        h, w = rgb.shape[:2]
        f = min(self.mh / h, self.mw / w)
        nh, nw = int(h * f), int(w * f)
        klein = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
        dy, dx = self.mh - nh, self.mw - nw
        oben, links = dy - dy // 2, dx - dx // 2
        x = np.full((self.mh, self.mw, 3), 114, np.float32)
        x[oben:oben + nh, links:links + nw] = klein
        return (x.transpose(2, 0, 1)[None] / 255).astype(self.typ), f, links, oben

    def _klein(self, rgb, box):
        x0, y0, x1, y1 = box
        ausschnitt = rgb[max(y0, 0):max(y1, y0 + 1), max(x0, 0):max(x1, x0 + 1)]
        if ausschnitt.size == 0:
            return None
        return cv2.resize(ausschnitt, (16, 16), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255

    def _seiten(self, rgb, boxen):
        kleine = [self._klein(rgb, b) for b in boxen]
        da = [i for i, k in enumerate(kleine) if k is not None]
        ergebnis = [True] * len(boxen)
        if not da:
            return ergebnis
        if self.batch:
            aus = self.seite.run([self.seite_aus], {self.seite_ein: np.stack([kleine[i] for i in da])})[0]
        else:
            aus = [self.seite.run([self.seite_aus], {self.seite_ein: kleine[i][None]})[0][0] for i in da]
        for i, a in zip(da, aus):
            ergebnis[i] = int(np.argmax(a)) == 1
        return ergebnis

    def erkennen(self, bild):
        rgb = cv2.cvtColor(bild, cv2.COLOR_BGR2RGB)
        y0 = int(Y_START * HOEHE)
        feld = rgb[y0:int(Y_ENDE * HOEHE)]
        x, f, links, oben = self._vorbereiten(feld)
        pred = self.netz.run([self.aus], {self.ein: x})[0][0]
        pred = pred[pred[:, 4] > MIN_SICHER]
        kandidaten = []
        for l, o, r, u, sicher, k in pred:
            box = (int((l - links) / f), int((o - oben) / f) + y0, int((r - links) / f), int((u - oben) / f) + y0)
            if self.eigenes:
                roh = NAMEN[int(k)]
                name, luft = ROH_INFO[roh]
            else:
                roh, name, luft = KLASSEN[int(k)]
            fx, fy = pixel_zu_feld((box[0] + box[2]) / 2, box[3])
            if roh in IGNORIEREN or (roh in ("cannon", "archer") and _im_turm(fx, fy)):
                continue
            kandidaten.append((roh, name, luft, fx, fy, box, float(sicher)))
        seiten = self._seiten(rgb, [c[5] for c in kandidaten])
        ergebnis = []
        for (roh, name, luft, fx, fy, box, sicher), gegner_seite in zip(kandidaten, seiten):
            gegner = (bool(self.eigene) and name not in self.eigene) or gegner_seite
            ergebnis.append((Einheit(name, fx, fy, luft, not gegner, roh), box, sicher))
        return ergebnis
