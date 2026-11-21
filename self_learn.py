import ctypes
import random
import time
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from crki.arena import tile_to_pixel, slot_pixel
from crki.dataset import Y0, Y1
from crki.emulator.window import DEVICE, WindowImage, fullscreen
from crki.emulator.gpg import Emulator
from crki.emulator.mouse import Mouse
from crki.vision.hand import HandDetector, elixir
from crki.vision.classes_new import NAMES
from ultralytics import YOLO

FOLDER = Path("data/dataset")
MODEL = Path("data/training/run/weights/best.pt")
LIST = FOLDER / "auto.txt"
TARGET = {"musketeer": 50, "skeleton": 40, "cannon": 25, "ice_golem": 25, "hog_rider": 20, "ice_spirit": 20}
F9, F10 = 0x78, 0x79
CARDS = {
    "HogRider": ("hog_rider", 4, 1, 1.2, 2.1),
    "Musketeer": ("musketeer", 4, 1, 4.0, 3.0),
    "Cannon": ("cannon", 3, 1, 6.0, 2.3),
    "IceGolemite": ("ice_golem", 2, 1, 4.0, 2.3),
    "IceSpirits": ("ice_spirit", 1, 1, 1.0, 2.1),
    "Skeletons": ("skeleton", 1, 4, 2.5, 2.1),
}
SPELLS = {"Log": 2, "Fireball": 4}
OWN = {k[0] for k in CARDS.values()}
STRICT = OWN - {"musketeer"}
RIVER = tile_to_pixel(0, 16.5)[1] - Y0


def pressed(code):
    return bool(ctypes.windll.user32.GetAsyncKeyState(code) & 1)


class Capture:
    def __init__(self):
        self.emu = Emulator()
        self.emu.connect()
        self.source = WindowImage()
        self.mouse = Mouse()
        self.left, self.f = 0, DEVICE[0] / 608
        self.hand = HandDetector()
        self.count = Counter()
        self.names = LIST.read_text().split() if LIST.exists() else []
        for n in self.names:
            for z in (FOLDER / "labels" / f"{n}.txt").read_text().splitlines():
                self.count[NAMES[int(z.split()[0])]] += 1
        self.model = YOLO(str(MODEL))
        self.cleanup()

    def cleanup(self):
        keep = []
        for n in self.names:
            text_lines = (FOLDER / "labels" / f"{n}.txt").read_text().splitlines()
            class_id = NAMES[int(text_lines[0].split()[0])]
            if class_id in STRICT:
                outcome = self.model.predict(str(FOLDER / "images" / f"{n}.jpg"), conf=0.1, imgsz=640, device=0, verbose=False)[0]
                seen = {NAMES[int(k)] for k in outcome.boxes.cls.tolist()}
                if class_id not in seen:
                    self.count[class_id] -= len(text_lines)
                    continue
            keep.append(n)
        if len(keep) < len(self.names):
            print(f"{len(self.names) - len(keep)} doubtful images removed")
        self.names = keep
        LIST.write_text("\n".join(self.names))

    def image(self):
        raw = None
        while raw is None:
            raw = self.source.screenshot()
        return fullscreen(raw)

    def place(self, slot, x, y):
        sx, sy = slot_pixel(slot)
        zx, zy = tile_to_pixel(x, y)
        self.mouse.place_card(self.left + round(sx * self.f), sy, self.left + round(zx * self.f), zy)

    def follow(self, card, x, y):
        class_id, _, amount, duration, wait_s = CARDS[card]
        px, py = tile_to_pixel(x, y)
        tracks = [(px, py - Y0 - 15)]
        start = time.time()
        while time.time() - start < wait_s:
            self.image()
        saved, areas = 0, []
        self.reasons = Counter()
        while time.time() - start < wait_s + duration:
            image = self.image()[Y0:Y1]
            outcome = self.model.predict(image, conf=0.1, imgsz=640, device=0, agnostic_nms=True, verbose=False)[0]
            box_list = [(x0, y0, x1, y1, NAMES[int(k)], c) for (x0, y0, x1, y1), k, c in zip(outcome.boxes.xyxy.tolist(), outcome.boxes.cls.tolist(), outcome.boxes.conf.tolist())]
            nearby = lambda b: min(np.hypot((b[0] + b[2]) / 2 - sx, (b[1] + b[3]) / 2 - sy) for sx, sy in tracks)
            hits = sorted((b for b in box_list if nearby(b) < 70), key=nearby)[:amount]
            if not hits:
                self.reasons["nothing found"] += 1
                time.sleep(0.15)
                continue
            enemy = [b for b in box_list if b not in hits and b[5] > 0.4 and b[4] not in OWN and (b[1] + b[3]) / 2 > RIVER and nearby(b) < 160]
            if class_id in STRICT and any(b[4] != class_id for b in hits):
                self.reasons["wrong sprite"] += 1
                continue
            if enemy or any(b[4] not in OWN and b[5] > 0.6 for b in hits):
                self.reasons["enemy nearby"] += 1
                continue
            splash = sum((b[2] - b[0]) * (b[3] - b[1]) for b in hits) / len(hits)
            if len(areas) >= 2 and splash > 2.5 * np.median(areas):
                self.reasons["box too large"] += 1
                continue
            areas.append(splash)
            tracks = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in hits]
            for b in hits:
                self.reasons["model saw " + b[4]] += 1
            self.store(image, class_id, hits)
            saved += 1
            time.sleep(0.3)
        return saved

    def store(self, image, class_id, hits):
        name = f"auto_{int(time.time() * 1000)}"
        h, w = image.shape[:2]
        k = NAMES.index(class_id)
        text_lines = [f"{k} {(x0 + x1) / 2 / w:.5f} {(y0 + y1) / 2 / h:.5f} {(x1 - x0) / w:.5f} {(y1 - y0) / h:.5f}" for x0, y0, x1, y1, *_ in hits]
        self.count[class_id] += len(hits)
        cv2.imwrite(str(FOLDER / "images" / f"{name}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 95])
        (FOLDER / "labels" / f"{name}.txt").write_text("\n".join(text_lines))
        self.names.append(name)
        LIST.write_text("\n".join(self.names))

    def game_round(self):
        image = self.image()
        cards = self.hand.hand(image)
        elix = elixir(image)
        pending = [(i, k[0]) for i, k in enumerate(cards) if k[0] in CARDS and self.count[CARDS[k[0]][0]] < TARGET[CARDS[k[0]][0]]]
        pending = [(i, n) for i, n in pending if CARDS[n][1] <= elix]
        if pending:
            slot, card = min(pending, key=lambda t: self.count[CARDS[t[1]][0]])
            if card == "Cannon":
                x, y = random.uniform(4, 14), random.uniform(19, 21)
            else:
                x, y = random.choice([random.uniform(6.2, 7.2), random.uniform(10.8, 11.8)]), random.uniform(24, 25.5)
            self.place(slot, x, y)
            n = self.follow(card, x, y)
            print(f"{card}: {n} images ({', '.join(f'{k} {v}' for k, v in self.reasons.items()) or 'all ok'}), progress: " + ", ".join(f"{CARDS[k][0]} {self.count[CARDS[k][0]]}/{TARGET[CARDS[k][0]]}" for k in CARDS))
            return
        if elix < 9:
            return
        for slot, k in enumerate(cards):
            if k[0] in SPELLS:
                self.place(slot, random.uniform(3, 15), 6)
            elif k[0] in CARDS:
                self.place(slot, random.choice([1, 17]), 30)
            else:
                continue
            time.sleep(1.5)
            return

    def start(self):
        print("Start a Training Camp game with your Hog 2.6 deck.")
        print("F9 = recording on/off, F10 = quit. I place cards myself and label them.")
        active = False
        while not pressed(F10):
            if pressed(F9):
                active = not active
                print("Capture", "ON" if active else "OFF")
            image = self.image()
            if active and sum(k[0] is not None for k in self.hand.hand(image)) >= 2:
                self.game_round()
            if all(self.count[k[0]] >= TARGET[k[0]] for k in CARDS.values()):
                print("Done, all cards have enough images")
                break
            time.sleep(0.05)
        print(f"{len(self.names)} auto-labeled images in {LIST}")


if __name__ == "__main__":
    Capture().start()
