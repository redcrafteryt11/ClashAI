import difflib
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from crki.vision.classes_new import NAMES

FOLDER = Path("data/arena_test" if "--arena" in sys.argv else "data/dataset")
CHECKED = FOLDER / "checked.txt"
WINDOW = "Correct"
GAME_GAP = 60000
ADOPT = 4500
DISTANCE = 2000
SAMPLE = 10
AUTO_ACCEPTED = FOLDER / "auto_accepted.txt"
PHANTOMS = FOLDER / "phantoms.txt"
TEACHER = FOLDER / "teacher"
GRID_LOG = FOLDER / "grid_checked.txt"
REVIEWED = FOLDER / "grid_reviewed.txt"
SUSPECT = 0.35
AUTO_CONF = 0.9
PHANTOM_HITS = 3
PHANTOM_RADIUS = 0.025
DEFAULT_SIZE = (0.06, 0.05)
SEARCH = 70
MIN_HITS = 0.45
MIN_SUGGESTION = 0.25
HANDLE = 7
PANEL_W = 220


def load_one(name):
    fpath = FOLDER / "labels" / f"{name}.txt"
    if not fpath.exists():
        return []
    return [[int(t[0]), *map(float, t[1:])] for t in (z.split() for z in fpath.read_text().splitlines()) if t]


def store(name, box_list):
    (FOLDER / "labels" / f"{name}.txt").write_text("\n".join(f"{k} {x:.5f} {y:.5f} {w:.5f} {h:.5f}" for k, x, y, w, h in box_list))
    with open(CHECKED, "a") as d:
        d.write(name + "\n")


GERMAN = {
    "walkuere": "valkyrie", "walküre": "valkyrie", "walkyrie": "valkyrie", "hexe": "witch", "nachthexe": "night_witch",
    "magier": "wizard", "eismagier": "ice_wizard", "elektromagier": "electro_wizard", "prinz": "prince", "prinzessin": "princess",
    "ritter": "knight", "riese": "giant", "minipekka": "minipekka", "mini_pekka": "minipekka", "pekka": "pekka",
    "widderreiterin": "ram_rider", "schweinereiter": "hog_rider", "musketierin": "musketeer", "kanone": "cannon",
    "eisgolem": "ice_golem", "eisgeist": "ice_spirit", "skelett": "skeleton", "skelette": "skeleton", "baumstamm": "the_log",
    "feuerball": "fireball", "babydrache": "baby_dragon", "infernodrache": "inferno_dragon", "elektrodrache": "electro_dragon",
    "magischer_bogenschuetze": "magic_archer", "bogenschuetze": "archer", "bogenschützin": "archer", "pfeile": "arrows",
    "pfeilgoblin": "dart_goblin", "speergoblin": "spear_goblin", "goblins": "goblin", "lakai": "minion", "lakaien": "minion",
    "heilerin": "battle_healer", "healer": "battle_healer", "royal_guard": "royal_guardian", "royale_guard": "royal_guardian",
    "rekrut": "royal_recruit", "barbar": "barbarian", "barbaren": "barbarian", "fledermaus": "bat", "holzfaeller": "lumberjack",
    "goblinstein_monster": "goblinstein_monster", "monster": "goblinstein_monster", "doktor": "goblinstein_doctor", "doctor": "goblinstein_doctor",
    "henker": "executioner", "bowler": "bowler", "drachen": "baby_dragon", "golem": "golem", "elixiergolem": "elixir_golem_large",
}


from crki.deck import DECK


def quick_classes():
    return [NAMES.index(n) for n in DECK["classes"] if n in NAMES][:10]


def find(text):
    text = text.strip().lower().replace(" ", "_").replace("-", "_")
    if not text:
        return []
    goal = GERMAN.get(text, text)
    exact = [i for i, n in enumerate(NAMES) if n == goal]
    begin = [i for i, n in enumerate(NAMES) if n.startswith(text)]
    german = [NAMES.index(v) for k, v in GERMAN.items() if k.startswith(text) and v in NAMES]
    part = [i for i, n in enumerate(NAMES) if text in n]
    similar = [NAMES.index(n) for n in difflib.get_close_matches(goal, NAMES, n=5, cutoff=0.5)]
    return list(dict.fromkeys(exact + begin + german + part + similar))[:9]


def box_sizes():
    names = list(dict.fromkeys(CHECKED.read_text().split()))[-1500:] if CHECKED.exists() else []
    sizes = {}
    for n in names:
        f = FOLDER / "labels" / f"{n}.txt"
        if f.exists():
            for t in (z.split() for z in f.read_text().splitlines()):
                if len(t) == 5:
                    sizes.setdefault(int(t[0]), []).append((float(t[3]), float(t[4])))
    return {k: tuple(np.median(np.array(v), axis=0)) for k, v in sizes.items() if len(v) >= 3}


def load_phantoms():
    if not PHANTOMS.exists():
        return []
    return [(int(t[0]), float(t[1]), float(t[2])) for t in (z.split() for z in PHANTOMS.read_text().splitlines()) if len(t) == 3]


def is_phantom(box, phantoms):
    return 0 < box[5] < AUTO_CONF and sum(k == box[0] and abs(x - box[1]) < PHANTOM_RADIUS and abs(y - box[2]) < PHANTOM_RADIUS for k, x, y in phantoms) >= PHANTOM_HITS


def iou(a, c):
    ax0, ay0, ax1, ay1 = a[1] - a[3] / 2, a[2] - a[4] / 2, a[1] + a[3] / 2, a[2] + a[4] / 2
    cx0, cy0, cx1, cy1 = c[1] - c[3] / 2, c[2] - c[4] / 2, c[1] + c[3] / 2, c[2] + c[4] / 2
    cut = max(0, min(ax1, cx1) - max(ax0, cx0)) * max(0, min(ay1, cy1) - max(ay0, cy0))
    return cut / max(a[3] * a[4] + c[3] * c[4] - cut, 1e-9)


def suspects(image, saved, suggestion):
    found = suggestion.box_list(image)
    if found is None:
        return None
    return [m for m in found if m[5] >= SUSPECT and not any(iou(m, g) > 0.3 for g in saved)]


def crowded(saved):
    return any(iou(a, c) > 0.6 for i, a in enumerate(saved) for c in saved[i + 1:])


def smart_review(pending, suggestion):
    keep, passed = [], []
    for name in pending:
        image = cv2.imread(str(FOLDER / "images" / f"{name}.jpg"))
        saved = load_one(name)
        found = suspects(image, saved, suggestion) if image is not None else None
        (keep if found is None or found or crowded(saved) else passed).append(name)
    with open(REVIEWED, "a") as d:
        d.write("".join(n + "\n" for n in passed))
    print(f"Review: {len(passed)} images look complete and pass, {len(keep)} have a possible missing unit or double box")
    return keep


def dedupe(boxes):
    kept = []
    for box in sorted(boxes, key=lambda z: -z[5]):
        if not any(iou(box, k) > (0.5 if box[0] == k[0] else 0.8) for k in kept):
            kept.append(box)
    return kept


class Suggestion:
    def __init__(self):
        self.e = None
        try:
            from crki.vision.units import UnitDetector
            e = UnitDetector()
            self.e = e if e.own_model else None
        except Exception as error:
            print("No new suggestions, using saved boxes:", error)

    def box_list(self, image, name=None):
        taught = TEACHER / f"{name}.txt"
        if name and taught.exists():
            return dedupe([[int(v[0]), *map(float, v[1:6])] for v in (line.split() for line in taught.read_text().splitlines()) if len(v) == 6])
        if not self.e:
            return None
        x, f, left, top_pad = self.e._prepare(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        pred = self.e.net.run([self.e.outp], {self.e.inp: x})[0][0]
        h, b = image.shape[:2]
        outp = []
        for l, o, r, u, s, k in pred[pred[:, 4] > MIN_SUGGESTION]:
            x0, y0, x1, y1 = (l - left) / f, (o - top_pad) / f, (r - left) / f, (u - top_pad) / f
            outp.append([int(k), (x0 + x1) / 2 / b, (y0 + y1) / 2 / h, (x1 - x0) / b, (y1 - y0) / h, float(s)])
        return dedupe(outp)


def follow(box, old_image, image):
    h, b = image.shape[:2]
    _, x, y, w, hh = box[:5]
    x0, y0, x1, y1 = int((x - w / 2) * b), int((y - hh / 2) * h), int((x + w / 2) * b), int((y + hh / 2) * h)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, b), min(y1, h)
    if x1 - x0 < 6 or y1 - y0 < 6:
        return None
    template = old_image[y0:y1, x0:x1]
    sx0, sy0 = max(x0 - SEARCH, 0), max(y0 - SEARCH, 0)
    crop_bounds = image[sy0:min(y1 + SEARCH, h), sx0:min(x1 + SEARCH, b)]
    if crop_bounds.shape[0] < template.shape[0] or crop_bounds.shape[1] < template.shape[1]:
        return None
    _, worth, _, (dx, dy) = cv2.minMaxLoc(cv2.matchTemplate(crop_bounds, template, cv2.TM_CCOEFF_NORMED))
    if worth < MIN_HITS:
        return None
    nx0, ny0 = sx0 + dx, sy0 + dy
    return [box[0], (nx0 + (x1 - x0) / 2) / b, (ny0 + (y1 - y0) / 2) / h, w, hh, -1.0]


def prepare(name, suggestion, image, prev, old_image, phantoms):
    saved = [[*box, 0.5] for box in load_one(name)]
    new = suggestion.box_list(image, name)
    if new is None:
        new = saved
    else:
        new = [m for m in new if not is_phantom(m, phantoms)]
        new += [g for g in saved if not any(iou(g, m) > 0.3 for m in new)]
    if not prev:
        return new
    prev = [v for p in prev if (v := follow(p, old_image, image))]
    if not prev:
        return new
    for m in new:
        p = max(prev, key=lambda p: iou(m, p))
        if iou(m, p) > 0.5:
            m[0], m[5] = p[0], 1.0
    for p in prev:
        if not any(m[0] == p[0] and iou(m, p) > 0.3 for m in new):
            new.append([*p[:5], -1.0])
    return new


def confident(box_list, prev):
    if any(box[5] < AUTO_CONF for box in box_list):
        return False
    return bool(box_list) or not prev


def color(conf):
    if conf < 0:
        return (255, 170, 0)
    if conf >= 0.7:
        return (0, 220, 0)
    return (0, 220, 255) if conf >= 0.4 else (0, 0, 255)


def corners(box, b, h):
    _, x, y, w, hh = box[:5]
    return (x - w / 2) * b, (y - hh / 2) * h, (x + w / 2) * b, (y + hh / 2) * h


def hardest_first(pending, suggestion):
    print(f"Sorting {len(pending)} images, hardest first ...")
    scores = {}
    for i, name in enumerate(pending):
        image = cv2.imread(str(FOLDER / "images" / f"{name}.jpg"))
        boxes = (suggestion.box_list(image, name) or []) if image is not None else []
        scores[name] = sum(1 - abs(box[5] - 0.55) / 0.45 for box in boxes if box[5] < 0.9)
        if i % 500 == 499:
            print(f"  {i + 1}/{len(pending)}")
    return sorted(pending, key=lambda n: -scores[n])


def select_pending():
    done = set(CHECKED.read_text().split()) if CHECKED.exists() else set()
    if "--check" in sys.argv:
        grid = list(dict.fromkeys(GRID_LOG.read_text().split()))
        sample = random.sample(grid, min(int(sys.argv[sys.argv.index("--check") + 1]), len(grid)))
        return sample, done, len(sample)
    if "--review" in sys.argv:
        seen = set(REVIEWED.read_text().split()) if REVIEWED.exists() else set()
        rest = [n for n in dict.fromkeys(GRID_LOG.read_text().split()) if n not in seen and (FOLDER / "images" / f"{n}.jpg").exists()]
        return rest, done, len(rest)
    recent = int(sys.argv[sys.argv.index("--last") + 1]) if "--last" in sys.argv else 0
    if recent:
        row = list(dict.fromkeys(CHECKED.read_text().split()))[-recent:]
        done -= set(row)
    if recent:
        pending = [n for n in row if (FOLDER / "images" / f"{n}.jpg").exists()]
    elif "--own" in sys.argv:
        pending = [n for n in (FOLDER / "own_open.txt").read_text().split() if n not in done]
    else:
        pending = sorted(p.stem for p in (FOLDER / "images").glob("*.jpg") if p.stem not in done and not p.stem.startswith(("syn_", "kcr_", "auto_")))
    if "--arena" not in sys.argv and not recent:
        test = Path("data/arena_test/images")
        pending = [n for n in pending if not (test / f"{n}.jpg").exists()]
    start_i, end_i = DECK["period"]
    prev = len(pending)
    pending = [n for n in pending if recent or not n.isdigit() or start_i <= int(n) < end_i]
    if prev != len(pending):
        print(f"Only images from games with this deck: {prev} -> {len(pending)} (other deck: $env:CRKI_DECK=\"hog26\")")
    pending = sorted(pending, key=lambda n: int(n) if n.isdigit() else 0)
    if "--all" not in sys.argv and not recent:
        thinned, last_time = [n for n in pending if not n.isdigit()], None
        pending_set = set(pending)
        timings = sorted({int(n) for n in pending if n.isdigit()} | {int(n) for n in done if n.isdigit()})
        for t in timings:
            if str(t) not in pending_set:
                last_time = t
            elif last_time is None or t - last_time >= DISTANCE:
                thinned.append(str(t))
                last_time = t
        print(f"Thinned: images at least {DISTANCE / 1000:.0f} s apart, {len(pending)} -> {len(thinned)}")
        pending = thinned
    return pending, done, recent


def main():
    if "--grid" in sys.argv:
        from correct_grid import run
        return run()
    fast = quick_classes()
    pending, done, recent = select_pending()
    suggestion = Suggestion()
    if "--review" in sys.argv and "--all" not in sys.argv:
        pending = smart_review(pending, suggestion)
    if "--hard" in sys.argv and (suggestion.e or TEACHER.exists()):
        pending = hardest_first(pending, suggestion)
    print(f"{len(pending)} images open, {len(done)} already checked")
    print("Drag = new box, click = new box in the usual size of the class (inside a box: hold Ctrl), drag box = move, drag corner = resize")
    print("1-0 = deck class, T = search in window (empty: enemies of this game), right click = delete")
    print("Space = ok, X = discard, Z = undo, B = boxes from previous image on/off, Esc = cancel new box, Q = quit")
    print("With --auto-accept, confident images pass automatically")
    sizes, phantoms = box_sizes(), load_phantoms()
    cv2.namedWindow(WINDOW)
    z = {"mouse": (0, 0), "mode": None, "new": None, "search": None, "adopt": "--no-prev" not in sys.argv, "added": 0, "removed": 0, "renamed": 0, "boxes": 0}
    recent, prev, prev_name, prev_image, game = None, None, None, None, Counter()
    start, managed, accepted = time.time(), 0, 0
    auto_accept = "--auto-accept" in sys.argv
    if auto_accept:
        print(f"Auto-accept mode: confident images pass automatically, every {SAMPLE}th is shown to you as a check")

    for nr, name in enumerate(pending):
        image = cv2.imread(str(FOLDER / "images" / f"{name}.jpg"))
        if image is None:
            print(f"{name}.jpg missing, skipped")
            continue
        h, b = image.shape[:2]
        close = prev_name and name.isdigit() and prev_name.isdigit()
        if not (close and int(name) - int(prev_name) < GAME_GAP):
            game = Counter()
        if recent:
            box_list = [[*box, 1.0] for box in load_one(name)]
            z["boxes"] += len(box_list)
            if "--review" in sys.argv:
                box_list += suspects(image, box_list, suggestion) or []
        else:
            box_list = prepare(name, suggestion, image, prev if z["adopt"] and close and int(name) - int(prev_name) < ADOPT else None, prev_image, phantoms)
        if auto_accept and not recent and confident(box_list, prev if close and int(name) - int(prev_name) < ADOPT else None):
            accepted += 1
            if random.random() >= 1 / SAMPLE:
                store(name, [box[:5] for box in box_list])
                with open(AUTO_ACCEPTED, "a") as d:
                    d.write(name + "\n")
                done.add(name)
                game.update(box[0] for box in box_list)
                prev, prev_name, prev_image = [list(box) for box in box_list], name, image
                continue
            print(f"Spot check: {name} would have been auto-accepted, please check")
        history = []
        z.update(mode=None, new=None, search=None)

        def under(px, py):
            hits = [i for i, box in enumerate(box_list) if corners(box, b, h)[0] <= px <= corners(box, b, h)[2] and corners(box, b, h)[1] <= py <= corners(box, b, h)[3]]
            return min(hits, key=lambda i: box_list[i][3] * box_list[i][4], default=None)

        def mouse(event, px, py, flags, _):
            z["mouse"] = (px, py)
            if event == cv2.EVENT_LBUTTONDOWN and px < b:
                z["start"] = (px, py)
                if not flags & cv2.EVENT_FLAG_CTRLKEY:
                    for i, box in enumerate(box_list):
                        x0, y0, x1, y1 = corners(box, b, h)
                        for ex, ey, fx, fy in ((x0, y0, x1, y1), (x1, y0, x0, y1), (x0, y1, x1, y0), (x1, y1, x0, y0)):
                            if abs(px - ex) <= HANDLE and abs(py - ey) <= HANDLE:
                                history.append([list(x) for x in box_list])
                                z.update(mode="resize", idx=i, fixed=(fx, fy))
                                return
                    i = under(px, py)
                    if i is not None:
                        history.append([list(x) for x in box_list])
                        z.update(mode="drag", idx=i, old=list(box_list[i]))
                        return
                z["mode"] = "new"
            elif event == cv2.EVENT_MOUSEMOVE and z["mode"] in ("drag", "resize"):
                box = box_list[z["idx"]]
                if z["mode"] == "drag":
                    box[1] = z["old"][1] + (px - z["start"][0]) / b
                    box[2] = z["old"][2] + (py - z["start"][1]) / h
                else:
                    fx, fy = z["fixed"]
                    box[1:5] = [(fx + px) / 2 / b, (fy + py) / 2 / h, max(abs(px - fx), 2) / b, max(abs(py - fy), 2) / h]
                box[5] = 1.0
            elif event == cv2.EVENT_LBUTTONUP:
                if z["mode"] == "new":
                    x0, y0 = z["start"]
                    if abs(px - x0) > 4 and abs(py - y0) > 4:
                        z["new"] = ((x0 + px) / 2 / b, (y0 + py) / 2 / h, abs(px - x0) / b, abs(py - y0) / h)
                    elif abs(px - x0) <= 4 and abs(py - y0) <= 4:
                        z["new"] = (px / b, py / h, None, None)
                z["mode"] = None
            elif event == cv2.EVENT_RBUTTONDOWN:
                i = under(px, py)
                if i is not None:
                    history.append([list(x) for x in box_list])
                    gone = box_list.pop(i)
                    z["removed"] += 1
                    if 0 < gone[5] < 1:
                        phantoms.append((gone[0], gone[1], gone[2]))
                        with open(PHANTOMS, "a") as d:
                            d.write(f"{gone[0]} {gone[1]:.4f} {gone[2]:.4f}\n")

        cv2.setMouseCallback(WINDOW, mouse)

        def assign_cls(k):
            nonlocal recent
            recent = k
            history.append([list(x) for x in box_list])
            if z["new"]:
                x, y, w, hh = z["new"]
                if w is None:
                    w, hh = sizes.get(k, DEFAULT_SIZE)
                box_list.append([k, x, y, w, hh, 1.0])
                z["new"] = None
                z["added"] += 1
            elif (i := under(*z["mouse"])) is not None:
                z["renamed"] += box_list[i][0] != k
                box_list[i][0], box_list[i][5] = k, 1.0
            z["search"] = None

        while True:
            if z["search"] is None:
                entry_list = []
            elif z["search"]:
                entry_list = find(z["search"])
            else:
                entry_list = [k for k, _ in game.most_common() if k not in fast][:9]
            display = image.copy()
            for box in box_list:
                x0, y0, x1, y1 = map(int, corners(box, b, h))
                c = color(box[5])
                cv2.rectangle(display, (x0, y0), (x1, y1), c, 1)
                text = NAMES[box[0]] + (f" {box[5]:.2f}" if 0 < box[5] < 1 else "")
                cv2.putText(display, text, (x0, y0 - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.4, c, 1)
            if z["mode"] == "new":
                cv2.rectangle(display, z["start"], z["mouse"], (255, 255, 255), 1)
            if z["new"]:
                cv2.putText(display, "Class? 1-0 or T", (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            panel = np.zeros((h, PANEL_W, 3), np.uint8)
            minutes = max((time.time() - start) / 60, 0.1)
            for j, (t, c) in enumerate(((f"Image {nr + 1} / {len(pending)}", (255, 255, 255)), (f"{managed / minutes:.1f} images/min", (200, 200, 200)))):
                cv2.putText(panel, t, (8, 20 + j * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 1)
            for i, k in enumerate(fast):
                cv2.putText(panel, f"{(i + 1) % 10}: {NAMES[k]}", (8, 72 + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
            if z["search"] is not None:
                caption = f"Search: {z['search']}_" if z["search"] else "Enemies of this game:"
                cv2.putText(panel, caption, (8, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1)
                for i, k in enumerate(entry_list):
                    cv2.putText(panel, f"{i + 1}: {NAMES[k]}", (8, 314 + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 220, 255), 1)
                cv2.putText(panel, "Enter = first, Esc = close", (8, 314 + 9 * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)
            for j, (t, c) in enumerate((("confident", color(0.9)), ("unsure", color(0.5)), ("very unsure", color(0.2)), ("from previous image", color(-1)))):
                cv2.putText(panel, t, (8, h - 90 + j * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1)
            per = z["added"] / max(managed, 1)
            for j, t in enumerate((f"Drawn: {z['added']} ({per:.1f}/image)", f"Deleted: {z['removed']}", f"Renamed: {z['renamed']}")):
                cv2.putText(panel, t, (8, h - 160 + j * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 200, 120), 1)
            cv2.imshow(WINDOW, np.hstack([display, panel]))
            keycode = cv2.waitKey(15) & 0xFF
            if keycode == 255:
                continue
            if z["search"] is not None:
                if keycode == 27:
                    z["search"] = None
                elif keycode == 8:
                    z["search"] = z["search"][:-1]
                elif keycode == 13 and entry_list:
                    assign_cls(entry_list[0])
                elif ord("1") <= keycode <= ord("9") and keycode - ord("1") < len(entry_list):
                    assign_cls(entry_list[keycode - ord("1")])
                elif chr(keycode).isalpha() or chr(keycode) in "_ ":
                    z["search"] += chr(keycode).lower()
                continue
            if ord("0") <= keycode <= ord("9"):
                number = (keycode - ord("1")) % 10
                if number < len(fast):
                    assign_cls(fast[number])
            elif keycode == 27:
                z["new"] = None
            elif keycode in (ord("t"), 9):
                z["search"] = ""
            elif keycode == ord("b"):
                z["adopt"] = not z["adopt"]
                if not z["adopt"]:
                    history.append([list(x) for x in box_list])
                    box_list[:] = [b for b in box_list if b[5] >= 0]
                print("Boxes from previous image:", "on" if z["adopt"] else "off")
            elif keycode == ord("z") and history:
                box_list[:] = history.pop()
            elif keycode == ord(" ") and not z["new"]:
                store(name, [box[:5] for box in box_list])
                if "--review" in sys.argv or "--check" in sys.argv:
                    with open(REVIEWED, "a") as d:
                        d.write(name + "\n")
                done.add(name)
                game.update(box[0] for box in box_list)
                prev, prev_name, prev_image = [list(box) for box in box_list], name, image
                managed += 1
                break
            elif keycode == ord("x"):
                os.remove(FOLDER / "images" / f"{name}.jpg")
                (FOLDER / "labels" / f"{name}.txt").unlink(missing_ok=True)
                break
            elif keycode == ord("q"):
                break
        if keycode == ord("q"):
            break
    with open(FOLDER / "correct_log.csv", "a") as d:
        d.write(f"{time.strftime('%Y-%m-%d %H:%M')},{' '.join(a for a in sys.argv[1:] if a.startswith('--'))},{managed},{z['added']},{z['removed']},{z['renamed']},{(time.time() - start) / 60:.1f}\n")
    print(f"Boxes: {z['added']} drawn, {z['removed']} deleted, {z['renamed']} renamed")
    if "--check" in sys.argv or "--review" in sys.argv:
        print(f"Grid check: {managed} images, {z['boxes']} boxes. Missing: {z['added']}, wrong: {z['removed']}, wrong name: {z['renamed']}")
    print(f"This session: {managed} images by hand, {accepted - accepted // SAMPLE} auto-accepted, in {(time.time() - start) / 60:.0f} min, {len(done)} checked in total")


if __name__ == "__main__":
    main()
