import random
import sys
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np

FOLDER = Path("data/dataset")
BACKGROUND = Path("data/backgrounds")
COUNT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 6000
GAP = 20000


def groups():
    names = sorted(int(p.stem) for p in (FOLDER / "images").glob("17*.jpg") if p.stem.isdigit())
    parts, current = [], []
    for n in names:
        if current and n - current[-1] > GAP:
            parts.append(current)
            current = []
        current.append(n)
    return parts + [current]


def backgrounds():
    BACKGROUND.mkdir(parents=True, exist_ok=True)
    done = []
    for i, group in enumerate(g for g in groups() if len(g) >= 40):
        for j in range(0, len(group) - 39, 200):
            goal = BACKGROUND / f"{group[j]}.jpg"
            if not goal.exists():
                part = group[j:j + 200][::max(1, len(group[j:j + 200]) // 40)]
                images = [cv2.imread(str(FOLDER / "images" / f"{n}.jpg")) for n in part]
                images = [b for b in images if b is not None and b.shape == images[0].shape]
                cv2.imwrite(str(goal), np.median(np.stack(images), axis=0).astype(np.uint8))
            done.append(goal)
    own_units = [cv2.imread(str(p)) for p in done]
    H, W = own_units[0].shape[:2]
    foreign = []
    for p in sorted((KATACR / "backgrounds").glob("*.jpg")):
        b = cv2.imread(str(p))
        h, w = b.shape[:2]
        height_px = int(w * H / W)
        top_pad = (h - height_px) // 2
        foreign.append(cv2.resize(b[top_pad:top_pad + height_px], (W, H)))
    print(f"{len(own_units)} own and {len(foreign)} KataCR backgrounds")
    return own_units, foreign


KATACR = Path("data/katacr")
SOURCE_WIDTH = 568
SPECIAL = {"goblin-brawler": "brawler", "elixir-golem-big": "elixir_golem_large", "elixir-golem-mid": "elixir_golem_medium", "mini-pekka": "minipekka", "phoenix-big": "phoenix_large"}
DECOR = ("background-items", "emote", "axe", "dirt", "bomb", "evolution-symbol", "ice-spirit-evolution-symbol", "skeleton-king-skill")


def class_id(folder):
    from crki.vision.classes_new import NAMES
    name = SPECIAL.get(folder, folder.removesuffix("-evolution").replace("-", "_"))
    return NAMES.index(name) if name in NAMES else None


def sprites():
    collection, decor = defaultdict(list), []
    for folder in sorted(p for p in KATACR.iterdir() if p.is_dir()):
        k = class_id(folder.name)
        if k is None and folder.name not in DECOR:
            continue
        for file in folder.glob("*.png"):
            image = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)
            if image is None or image.ndim != 3 or image.shape[2] != 4:
                continue
            (decor if k is None else collection[k]).append(image)
    from crki.vision.classes_new import NAMES
    own_units = 0
    for folder in sorted(p for p in Path("data/own_sprites").glob("*") if p.is_dir() and p.name in NAMES):
        for file in folder.glob("*.png"):
            image = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)
            if image is not None and image.ndim == 3 and image.shape[2] == 4:
                collection[NAMES.index(folder.name)] += [image] * 3
                own_units += 1
    print(f"{sum(map(len, collection.values()))} sprites from {len(collection)} classes, {own_units} of them from your games, {len(decor)} decor parts")
    return collection, decor


def crop_to(image):
    ys, xs = np.nonzero(image[..., 3] > 30)
    if len(xs) == 0:
        return None
    return image[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def assign_cls(goal, sprite, x, y):
    h, w = sprite.shape[:2]
    a = sprite[..., 3:4].astype(np.float32) / 255
    goal[y:y + h, x:x + w] = goal[y:y + h, x:x + w] * (1 - a) + sprite[..., :3].astype(np.float32) * a


def prepare(sprite, W):
    s = W / SOURCE_WIDTH * random.uniform(0.9, 1.1)
    sprite = cv2.resize(sprite, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
    color = sprite[..., :3].astype(np.float32) * random.uniform(0.9, 1.1) + random.uniform(-8, 8)
    sprite[..., :3] = np.clip(color, 0, 255).astype(np.uint8)
    return crop_to(sprite)


def build(background, collection, decor, classes, weights):
    image = background.astype(np.float32).copy()
    H, W = image.shape[:2]
    plan = []
    for _ in range(random.randint(0, 3)):
        plan.append((None, random.choice(decor)))
    for k in random.choices(classes, weights, k=random.randint(3, 14)):
        plan.append((k, random.choice(collection[k])))
    parts = []
    for k, sprite in plan:
        sprite = prepare(sprite.copy(), W)
        if sprite is None:
            continue
        h, w = sprite.shape[:2]
        if h >= H * 0.5 or w >= W * 0.6 or h < 4 or w < 4:
            continue
        x = random.randint(0, W - w)
        y = random.randint(int(H * 0.04), int(H * 0.88) - h)
        parts.append((y + h, k, sprite, x, y))
    labels = []
    for _, k, sprite, x, y in sorted(parts, key=lambda t: t[0]):
        assign_cls(image, sprite, x, y)
        if k is not None:
            h, w = sprite.shape[:2]
            labels.append(f"{k} {(x + w / 2) / W:.6f} {(y + h / 2) / H:.6f} {w / W:.6f} {h / H:.6f}")
    return image.astype(np.uint8), labels


def main():
    random.seed(1)
    own_units, foreign = backgrounds()
    collection, decor = sprites()
    classes = sorted(collection)
    hog = {"hog_rider", "musketeer", "cannon", "ice_golem", "ice_spirit", "skeleton", "the_log", "fireball"}
    from crki.vision.classes_new import NAMES
    weights = [3.0 if NAMES[k] in hog else 1.0 for k in classes]
    entry_list = []
    for i in range(COUNT):
        if random.random() < 0.5:
            background = random.choices(own_units, [1] * (len(own_units) - 4) + [3] * 4)[0]
        else:
            background = random.choice(foreign)
        image, labels = build(background, collection, decor, classes, weights)
        name = f"syn_{i:05d}"
        cv2.imwrite(str(FOLDER / "images" / f"{name}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 90])
        (FOLDER / "labels" / f"{name}.txt").write_text("\n".join(labels))
        entry_list.append(name)
        if i % 500 == 0:
            print(f"  {i}/{COUNT}")
    (FOLDER / "synthetic.txt").write_text("\n".join(entry_list))
    print(f"Done: {COUNT} images, now python train_model.py")


if __name__ == "__main__":
    main()
