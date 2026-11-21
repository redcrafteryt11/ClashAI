import json
import time
import uuid
from pathlib import Path
import cv2
import numpy as np
from crki.deck import file

END_IMAGES = Path("data/debug/end")


def outcome(image):
    r, g, b = (image[:, :, i].astype(int) for i in (2, 1, 0))
    red = np.where(((r > 140) & (g < 70) & (b < 120)).mean(1) > 0.5)[0]
    blue = np.where(((b > 150) & (r < 100) & (g > 60)).mean(1) > 0.5)[0]
    if not len(red) or not len(blue) or red[0] >= blue[0]:
        return None
    gold = (r > 200) & (g > 150) & (b < 100)
    enemy = int(gold[max(red[0] - 110, 0):red[0]].sum())
    ours = int(gold[max(blue[0] - 110, 0):blue[0]].sum())
    if enemy > 1.5 * ours and enemy > 800:
        return False
    if ours > 1.5 * enemy and ours > 800:
        return True
    return None


def store(moves, win, image):
    if sum(z["side"] == 0 for z in moves) < 3:
        return False
    END_IMAGES.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(END_IMAGES / f"{int(time.time())}_{win}.jpg"), image)
    goal = file("bot")
    goal.parent.mkdir(parents=True, exist_ok=True)
    with open(goal, "a") as d:
        d.write(json.dumps({"tag": uuid.uuid4().hex, "timestamp": time.time(), "side": "team", "win": win, "normalized": True, "moves": moves}) + "\n")
    return True
