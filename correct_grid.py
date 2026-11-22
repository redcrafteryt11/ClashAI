import sys
import time
import cv2
import numpy as np
from correct import AUTO_CONF, FOLDER, GRID_LOG, NAMES, PHANTOMS, Suggestion, color, find, hardest_first, iou, is_phantom, load_one, load_phantoms, quick_classes, select_pending, store

WINDOW = "Grid"
TILE = 100
LABEL = 16
HEADER = 30
COLS = 11
ROWS = 5
MARGIN = 0.8
MIN_CROP = 48
BATCH = 150


def batch_size():
    i = sys.argv.index("--grid") + 1
    return int(sys.argv[i]) if i < len(sys.argv) and sys.argv[i].isdigit() else BATCH


def detect(name, image, suggestion, phantoms):
    saved = [[*box, 0.5] for box in load_one(name)]
    new = suggestion.box_list(image, name)
    if "--last" in sys.argv:
        return [[*box[:5], 1.0] for box in saved], [m for m in new or [] if not any(iou(g, m) > 0.3 for g in saved)]
    if new is None:
        return saved
    new = [m for m in new if not is_phantom(m, phantoms)]
    return new + [g for g in saved if not any(iou(g, m) > 0.3 for m in new)]


def tile(image, box):
    h, b = image.shape[:2]
    _, x, y, w, hh = box[:5]
    s = int(max(w * b, hh * h, MIN_CROP / (1 + MARGIN)) * (1 + MARGIN))
    cx, cy = x * b, y * h
    x0, y0 = int(cx - s / 2), int(cy - s / 2)
    pad = cv2.copyMakeBorder(image, s, s, s, s, cv2.BORDER_CONSTANT)
    crop = cv2.resize(pad[y0 + s:y0 + 2 * s, x0 + s:x0 + 2 * s], (TILE, TILE))
    f = TILE / s
    p0 = (int((cx - w * b / 2 - x0) * f), int((cy - hh * h / 2 - y0) * f))
    p1 = (int((cx + w * b / 2 - x0) * f), int((cy + hh * h / 2 - y0) * f))
    cv2.rectangle(crop, p0, p1, color(box[5]), 1)
    return crop


def load_batch(names, suggestion, phantoms):
    items, images = [], []
    for i, name in enumerate(names):
        image = cv2.imread(str(FOLDER / "images" / f"{name}.jpg"))
        if image is None:
            continue
        boxes = detect(name, image, suggestion, phantoms)
        kept, boxes = boxes if isinstance(boxes, tuple) else ([], boxes)
        if not boxes:
            continue
        images.append(name)
        items += [{"name": name, "box": box, "cls": box[0], "gone": False, "hidden": True} for box in kept]
        items += [{"name": name, "box": box, "cls": box[0], "gone": bool(kept) or "--last" in sys.argv, "tile": tile(image, box)} for box in boxes]
        if i % 50 == 49:
            print(f"  {i + 1}/{len(names)}")
    return items, images


def pages(items):
    items = [it for it in items if not it.get("hidden")]
    unsure = {}
    for it in items:
        unsure[it["cls"]] = unsure.get(it["cls"], 0) + (it["box"][5] < AUTO_CONF)
    order = sorted(items, key=lambda it: (-unsure[it["cls"]], it["cls"], it["box"][5]))
    groups, out = {}, []
    for it in order:
        groups.setdefault(it["cls"], []).append(it)
    for k, group in groups.items():
        per = COLS * ROWS
        out += [(k, group[j:j + per], j // per + 1, -(-len(group) // per)) for j in range(0, len(group), per)]
    return out


def render(page, nr, total, z, speed):
    k, group, part, parts = page
    canvas = np.zeros((HEADER + ROWS * (TILE + LABEL), COLS * TILE, 3), np.uint8)
    title = f"{NAMES[k]}  ({part}/{parts})   page {nr + 1}/{total}   {speed:.1f} images/min"
    cv2.putText(canvas, title, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    for i, it in enumerate(group):
        x, y = i % COLS * TILE, HEADER + i // COLS * (TILE + LABEL)
        cell = it["tile"].copy()
        if it["gone"]:
            cell = (cell * 0.35).astype(np.uint8)
            cv2.line(cell, (0, 0), (TILE - 1, TILE - 1), (0, 0, 255), 3)
            cv2.line(cell, (TILE - 1, 0), (0, TILE - 1), (0, 0, 255), 3)
        canvas[y:y + TILE, x:x + TILE] = cell
        changed = it["cls"] != it["box"][0]
        text = NAMES[it["cls"]][:14] if changed else f"{it['box'][5]:.2f}" if 0 < it["box"][5] < 1 else ""
        cv2.putText(canvas, text, (x + 3, y + TILE + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 220, 255) if changed else color(it["box"][5]), 1)
        cv2.rectangle(canvas, (x, y), (x + TILE - 1, y + TILE - 1), (60, 60, 60), 1)
    if z["search"] is not None:
        options = find(z["search"]) if z["search"] else []
        line = f"Search: {z['search']}_  " + "  ".join(f"{i + 1}:{NAMES[o]}" for i, o in enumerate(options))
        cv2.rectangle(canvas, (0, 0), (canvas.shape[1], HEADER), (40, 40, 0), -1)
        cv2.putText(canvas, line[:150], (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1)
    return canvas


def save(items, images, flagged, phantoms):
    stored = 0
    with open(PHANTOMS, "a") as d:
        for name in images:
            if name in flagged:
                continue
            own = [it for it in items if it["name"] == name]
            for it in own:
                if it["gone"] and "--last" not in sys.argv and 0 < it["box"][5] < 1 and it["cls"] == it["box"][0]:
                    d.write(f"{it['box'][0]} {it['box'][1]:.4f} {it['box'][2]:.4f}\n")
                    phantoms.append(tuple(it["box"][:3]))
            store(name, [[it["cls"], *it["box"][1:5]] for it in own if not it["gone"]])
            with open(GRID_LOG, "a") as g:
                g.write(name + "\n")
            stored += 1
    return stored


def review(items, images, fast, start, managed):
    book = pages(items)
    z = {"mouse": (0, 0), "search": None, "click": None}
    history, flagged, nr, top = [], set(), 0, 0

    def mouse(event, px, py, flags, _):
        z["mouse"] = (px, py)
        if event == cv2.EVENT_LBUTTONDOWN:
            z["click"] = (px, py)

    cv2.namedWindow(WINDOW)
    cv2.setMouseCallback(WINDOW, mouse)

    def hovered():
        px, py = z["mouse"]
        if py < HEADER:
            return None
        i = (py - HEADER) // (TILE + LABEL) * COLS + px // TILE
        group = book[nr][1]
        return group[i] if 0 <= i < len(group) and px < COLS * TILE else None

    def set_cls(k):
        it = hovered()
        if it:
            history.append((it, "cls", it["cls"]))
            it["cls"], it["gone"] = k, False
        z["search"] = None

    while True:
        speed = managed / max((time.time() - start) / 60, 0.1)
        cv2.imshow(WINDOW, render(book[nr], nr, len(book), z, speed))
        if z["click"]:
            z["mouse"], z["click"] = z["click"], None
            it = hovered()
            if it:
                history.append((it, "gone", it["gone"]))
                it["gone"] = not it["gone"]
        key = cv2.waitKey(15) & 0xFF
        if key == 255:
            continue
        if z["search"] is not None:
            options = find(z["search"]) if z["search"] else []
            if key == 27:
                z["search"] = None
            elif key == 8:
                z["search"] = z["search"][:-1]
            elif key == 13 and options:
                set_cls(options[0])
            elif ord("1") <= key <= ord("9") and key - ord("1") < len(options):
                set_cls(options[key - ord("1")])
            elif chr(key).isalpha() or chr(key) == "_":
                z["search"] += chr(key).lower()
            continue
        if ord("0") <= key <= ord("9"):
            number = (key - ord("1")) % 10
            if number < len(fast):
                set_cls(fast[number])
        elif key in (ord("t"), 9):
            z["search"] = ""
        elif key == ord("a"):
            group = book[nr][1]
            state = not all(it["gone"] for it in group)
            history += [(it, "gone", it["gone"]) for it in group]
            for it in group:
                it["gone"] = state
        elif key == ord("o") and (it := hovered()):
            flagged ^= {it["name"]}
            print(f"{it['name']}: {'left for normal mode' if it['name'] in flagged else 'back in grid'}")
        elif key == ord("z") and history:
            it, field, old = history.pop()
            it[field] = old
        elif key in (ord(" "), 13):
            if nr + 1 == len(book):
                return flagged, False
            nr += 1
            top = max(top, nr)
        elif key == 8 and nr > 0:
            nr -= 1
        elif key == ord("q"):
            unseen = {it["name"] for page in book[top + 1:] for it in page[1]}
            print(f"{len(unseen)} images not reached yet, they stay open")
            return flagged | unseen, True


def run():
    fast = quick_classes()
    pending, done, _ = select_pending()
    suggestion = Suggestion()
    if "--hard" in sys.argv and suggestion.e:
        pending = hardest_first(pending, suggestion)
    size, phantoms = batch_size(), load_phantoms()
    print(f"{len(pending)} images open, {len(done)} already checked, batches of {size}")
    print("Click tile = delete/restore, hover + 1-0 = deck class, hover + T = search class, A = whole page delete/restore")
    print("O = leave this image for normal mode, Z = undo, Space/Enter = next page, Backspace = back, Q = save and quit")
    start, managed = time.time(), 0
    for j in range(0, len(pending), size):
        print(f"Loading batch {j // size + 1} ...")
        items, images = load_batch(pending[j:j + size], suggestion, phantoms)
        if not items:
            continue
        flagged, stop = review(items, images, fast, start, managed)
        managed += save(items, images, flagged, phantoms)
        print(f"Saved, {managed} images in {(time.time() - start) / 60:.0f} min, {len(flagged)} not saved")
        if stop:
            break
    cv2.destroyAllWindows()
