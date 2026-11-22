import os
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as pos
from crki.arena import pixel_to_tile
from crki.brain.rules import Unit
from crki.vision.classes import CLASSES
from crki.vision.classes_new import NAMES, RAW_INFO

MODELS = Path(__file__).resolve().parents[2] / "references" / "ClashRoyaleBuildABot" / "clashroyalebuildabot" / "models"
OWN_MODEL = Path(__file__).resolve().parents[2] / "data" / "model" / "units.onnx"
SIDE_BATCH = Path(__file__).resolve().parents[2] / "data" / "model" / "side_batch.onnx"
ORDER = ("TensorrtExecutionProvider", "CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider")
WIDTH, HEIGHT = 608, 1080
Y_START, Y_END = 0.05, 0.80
MIN_CONF = 0.35
ENEMY_CONF = 0.5
TOWER_ZONES = ((1.0, 5.0, 6.0, 11.0), (12.0, 5.0, 17.0, 11.0), (6.0, 0.0, 12.0, 6.0), (1.0, 21.0, 6.0, 27.0), (12.0, 21.0, 17.0, 27.0), (6.0, 26.0, 12.0, 32.0))
IGNORE = {"giant_snowball", "royal_guardian"}


def _in_tower(x, y):
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in TOWER_ZONES)


def _session(fpath, cpu_only=False):
    wish = os.environ.get("CRKI_PROVIDER")
    row = (wish, "CPUExecutionProvider") if wish else ORDER
    provider_list = ["CPUExecutionProvider"] if cpu_only else [p for p in row if p in pos.get_available_providers()]
    s = pos.InferenceSession(str(fpath), providers=provider_list)
    print(f"{Path(fpath).name} runs on: {s.get_providers()[0]}")
    return s, s.get_inputs()[0].name, s.get_outputs()[0].name


class UnitDetector:
    def __init__(self, own_cards=()):
        self.own_model = OWN_MODEL.exists()
        self.net, self.inp, self.outp = _session(OWN_MODEL if self.own_model else MODELS / "units_M_480x352.onnx")
        self.side, self.side_in, self.side_out = _session(SIDE_BATCH if SIDE_BATCH.exists() else MODELS / "side.onnx", cpu_only=True)
        self.batch = SIDE_BATCH.exists()
        self.dtype_k = np.float16 if "float16" in self.net.get_inputs()[0].type else np.float32
        self.mh, self.mw = self.net.get_inputs()[0].shape[2:]
        self.own_units = set(own_cards)

    def _prepare(self, rgb):
        h, w = rgb.shape[:2]
        f = min(self.mh / h, self.mw / w)
        nh, nw = int(h * f), int(w * f)
        small = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
        dy, dx = self.mh - nh, self.mw - nw
        top_pad, left = dy - dy // 2, dx - dx // 2
        x = np.full((self.mh, self.mw, 3), 114, np.float32)
        x[top_pad:top_pad + nh, left:left + nw] = small
        return (x.transpose(2, 0, 1)[None] / 255).astype(self.dtype_k), f, left, top_pad

    def _small(self, rgb, box):
        x0, y0, x1, y1 = box
        crop = rgb[max(y0, 0):max(y1, y0 + 1), max(x0, 0):max(x1, x0 + 1)]
        if crop.size == 0:
            return None
        return cv2.resize(crop, (16, 16), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255

    def _sides(self, rgb, box_list):
        smalls = [self._small(rgb, b) for b in box_list]
        present = [i for i, k in enumerate(smalls) if k is not None]
        outcome = [True] * len(box_list)
        if not present:
            return outcome
        if self.batch:
            outp = self.side.run([self.side_out], {self.side_in: np.stack([smalls[i] for i in present])})[0]
        else:
            outp = [self.side.run([self.side_out], {self.side_in: smalls[i][None]})[0][0] for i in present]
        for i, a in zip(present, outp):
            outcome[i] = int(np.argmax(a)) == 1
        return outcome

    def detect(self, image):
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        y0 = int(Y_START * HEIGHT)
        tile = rgb[y0:int(Y_END * HEIGHT)]
        x, f, left, top_pad = self._prepare(tile)
        pred = self.net.run([self.outp], {self.inp: x})[0][0]
        pred = pred[pred[:, 4] > MIN_CONF]
        candidates = []
        for l, o, r, u, confident, k in pred:
            box = (int((l - left) / f), int((o - top_pad) / f) + y0, int((r - left) / f), int((u - top_pad) / f) + y0)
            if self.own_model:
                raw = NAMES[int(k)]
                name, air = RAW_INFO[raw]
            else:
                raw, name, air = CLASSES[int(k)]
            fx, fy = pixel_to_tile((box[0] + box[2]) / 2, box[3])
            if raw in IGNORE or (raw in ("cannon", "archer") and _in_tower(fx, fy)):
                continue
            candidates.append((raw, name, air, fx, fy, box, float(confident)))
        sides = self._sides(rgb, [c[5] for c in candidates])
        outcome = []
        for (raw, name, air, fx, fy, box, confident), enemy_side in zip(candidates, sides):
            enemy = (bool(self.own_units) and name not in self.own_units) or enemy_side
            if enemy and confident < ENEMY_CONF:
                continue
            outcome.append((Unit(name, fx, fy, air, not enemy, raw), box, confident))
        return outcome
