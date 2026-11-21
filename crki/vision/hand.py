import re
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from crki.vision.card_names import to_card
from crki.vision.layout import ELIXIR_PER, ELIXIR_X0, ELIXIR_Y, SLOTS, SEARCH_MARGIN, SEARCH_Y, TEMPLATE_MARGIN, TEMPLATE_Y

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
FOLDER = DATA_DIR / "card_images"
OWN = DATA_DIR / "cards_own"
UNKNOWN = DATA_DIR / "cards_unknown"
BLOCKS = 4
THRESHOLD = 0.6
CROP = (0.14, 0.86, 0.12, 0.60)
SCALE = 0.76


def _gray(x):
    return cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)


def _search_area(image, slot):
    x0, x1 = SLOTS[slot]
    return _gray(image[SEARCH_Y[0]:SEARCH_Y[1], x0 + SEARCH_MARGIN:x1 - SEARCH_MARGIN])


def _from_icon(fpath):
    im = cv2.imread(str(fpath), cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 4:
        a = im[:, :, 3:] / 255.0
        im = (im[:, :, :3] * a + 30 * (1 - a)).astype(np.uint8)
    h, w = im.shape[:2]
    x0, x1, y0, y1 = CROP
    return cv2.resize(_gray(im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]), None, fx=SCALE, fy=SCALE)


def _template(image, slot):
    x0, x1 = SLOTS[slot]
    return _gray(image[TEMPLATE_Y[0]:TEMPLATE_Y[1], x0 + TEMPLATE_MARGIN:x1 - TEMPLATE_MARGIN])


def templates():
    outcome = {}
    for p in FOLDER.glob("*.png"):
        name, form = to_card(p.stem)
        if name:
            outcome[(name, form)] = _from_icon(p)
    for p in OWN.glob("*.png"):
        base_name = re.sub(r"_\d+$", "", p.stem)
        name, _, form = base_name.partition("__")
        outcome[(name, form) if (name, form) not in outcome or p.stem == base_name else (name, form, p.stem)] = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
    return outcome


def remember_unknown(image, slot):
    UNKNOWN.mkdir(parents=True, exist_ok=True)
    new = _template(image, slot)
    for p in UNKNOWN.glob("*.png"):
        old = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if old is not None and old.shape == new.shape and _similarity(_search_area(image, slot), old) > 0.8:
            return
    cv2.imwrite(str(UNKNOWN / f"{len(list(UNKNOWN.glob('*.png')))}.png"), new)


def _similarity(crop_bounds, template):
    th, tw = template.shape
    height_px, width_px = crop_bounds.shape[0] - th + 1, crop_bounds.shape[1] - tw + 1
    if height_px < 1 or width_px < 1:
        return -1.0
    cards = []
    for by in range(BLOCKS):
        for bx in range(BLOCKS):
            y0, y1 = by * th // BLOCKS, (by + 1) * th // BLOCKS
            x0, x1 = bx * tw // BLOCKS, (bx + 1) * tw // BLOCKS
            block = template[y0:y1, x0:x1]
            if block.std() < 12:
                continue
            k = cv2.matchTemplate(crop_bounds, block, cv2.TM_CCOEFF_NORMED)
            cards.append(k[y0:y0 + height_px, x0:x0 + width_px])
    if len(cards) < 6:
        return -1.0
    pile = np.stack(cards)
    half_k = len(cards) // 2
    return float((-np.partition(-pile, half_k - 1, axis=0)[:half_k]).mean(axis=0).max())


class HandDetector:
    def __init__(self, allowed=None):
        self.all_cards = templates()
        self.allowed = {k: v for k, v in self.all_cards.items() if k[0] in allowed} if allowed else None
        self.deck = {}
        self.seen = Counter()
        self.memo = [None] * 4
        self.small = {k: cv2.resize(v, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for k, v in self.all_cards.items()}

    def _preselect(self, crop_bounds, count=12, source=None):
        source = source or self.all_cards
        b = cv2.resize(crop_bounds, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        coarse = {k: float(cv2.matchTemplate(b, self.small[k], cv2.TM_CCOEFF_NORMED).max()) for k in source if self.small[k].shape[0] <= b.shape[0] and self.small[k].shape[1] <= b.shape[1]}
        top = sorted(coarse, key=coarse.get, reverse=True)[:count]
        return {k: source[k] for k in top}

    def new_game(self):
        self.deck = {}
        self.seen = Counter()

    def _slot(self, image, slot):
        crop_bounds = _search_area(image, slot)
        if _empty(image, slot):
            self.memo[slot] = None
            return None, "", 0.0
        small = cv2.resize(crop_bounds, (24, 24)).astype(np.int16)
        old = self.memo[slot]
        if old is not None and np.abs(old[0] - small).mean() < 6:
            return old[1]
        outcome = self._detect(image, slot, crop_bounds)
        self.memo[slot] = (small, outcome)
        return outcome

    def _detect(self, image, slot, crop_bounds):
        candidates = self._preselect(crop_bounds, 5, self.allowed) if self.allowed else (self.deck if len({k[0] for k in self.deck}) >= 8 else self._preselect(crop_bounds))
        scores = {k: _similarity(crop_bounds, v) for k, v in candidates.items()}
        if not scores:
            return None, "", 0.0
        winner = max(scores, key=scores.get)
        if scores[winner] < THRESHOLD:
            if not _empty(image, slot) and playable(image, slot):
                remember_unknown(image, slot)
            return None, "", scores[winner]
        if scores[winner] > 0.75:
            self.seen[winner] += 1
            if self.seen[winner] >= 3:
                self.deck[winner] = self.all_cards[winner]
        return winner[0], winner[1], scores[winner]

    def hand(self, image):
        outcome = []
        for i in range(4):
            name, form, worth = self._slot(image, i)
            outcome.append((name, worth, name is not None and playable(image, i), form))
        return outcome


def _empty(image, slot):
    x0, x1 = SLOTS[slot]
    crop = image[TEMPLATE_Y[0]:TEMPLATE_Y[1], x0 + TEMPLATE_MARGIN:x1 - TEMPLATE_MARGIN]
    b, g, r = (crop[:, :, i].mean() for i in range(3))
    return _gray(crop).std() < 18 and b > r + 40


def playable(image, slot):
    x0, x1 = SLOTS[slot]
    hsv = cv2.cvtColor(image[TEMPLATE_Y[0]:TEMPLATE_Y[1], x0 + TEMPLATE_MARGIN:x1 - TEMPLATE_MARGIN], cv2.COLOR_BGR2HSV)
    return float(hsv[:, :, 1].mean()) > 25


def elixir(image):
    line = image[ELIXIR_Y[0]:ELIXIR_Y[1]].mean(axis=0)
    b, g, r = line[:, 0], line[:, 1], line[:, 2]
    pink = np.where((r > 150) & (b > 150) & (g < 110))[0]
    pink = pink[pink >= 150]
    if not len(pink):
        return 0.0
    return round(max(0.0, min(10.0, (pink[-1] - ELIXIR_X0) / ELIXIR_PER)), 1)
