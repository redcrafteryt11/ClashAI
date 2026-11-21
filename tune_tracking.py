import bisect
import json
from collections import defaultdict
import random
from crki.versions import backup
from crki.world.enemy_track import RECORD, PARAMS

COMBOS = [(0.35, 0.05), (0.45, 0.10), (0.55, 0.15), (0.65, 0.15), (0.65, 0.20), (0.75, 0.25), (0.85, 0.35)]
HORIZONS = (0.3, 0.7, 1.0)


def load_tracks():
    raw = defaultdict(list)
    for line in open(RECORD):
        parts = line.split()
        if len(parts) == 5:
            raw[(parts[0], parts[1])].append(tuple(map(float, parts[2:])))
    tracks = []
    for keyname, points in raw.items():
        active = []
        for t, x, y in sorted(points):
            fitting = min((s for s in active if t - s[-1][0] < 0.4 and abs(s[-1][1] - x) + abs(s[-1][2] - y) < 2.5), key=lambda s: abs(s[-1][1] - x) + abs(s[-1][2] - y), default=None)
            if fitting:
                fitting.append((t, x, y))
            else:
                active.append([(t, x, y)])
        tracks += [(game_points, s) for s in active if len(s) >= 10 for game_points in [keyname[0]]]
    return tracks


def world(track, i, j):
    t0, x0, y0 = track[max(i - 5, 0)]
    t1, x1, y1 = track[i]
    t2, x2, y2 = track[j]
    before = ((x1 - x0) / max(t1 - t0, 0.05), (y1 - y0) / max(t1 - t0, 0.05))
    after = ((x2 - x1) / max(t2 - t1, 0.05), (y2 - y1) / max(t2 - t1, 0.05))
    a, b = (before[0] ** 2 + before[1] ** 2) ** 0.5, (after[0] ** 2 + after[1] ** 2) ** 0.5
    if b < 0.2:
        return "stands"
    if a > 0.3 and (before[0] * after[0] + before[1] * after[1]) / (a * b) < 0.5:
        return "turns"
    return "walks"


def error(track, alpha, beta):
    timings = [p[0] for p in track]
    x, y, vx, vy, t = track[0][1], track[0][2], 0.0, 0.0, track[0][0]
    total_sum = defaultdict(list)
    for i, (tm, mx, my) in enumerate(track[1:], 1):
        dt = max(tm - t, 0.02)
        px, py = x + vx * dt, y + vy * dt
        fx, fy = mx - px, my - py
        x, y = px + alpha * fx, py + alpha * fy
        vx, vy = vx + beta * fx / dt, vy + beta * fy / dt
        t = tm
        if i < 3:
            continue
        for h in HORIZONS:
            j = bisect.bisect_left(timings, tm + h)
            if j < len(track) and abs(track[j][0] - tm - h) < 0.1:
                f = ((x + vx * h - track[j][1]) ** 2 + (y + vy * h - track[j][2]) ** 2) ** 0.5
                total_sum[h].append(f)
                if h == 0.7:
                    total_sum[world(track, i, j)].append(f)
    return total_sum


def rate(tracks, alpha, beta):
    total = defaultdict(list)
    for _, s in tracks:
        for k, w in error(s, alpha, beta).items():
            total[k] += w
    return {k: sum(w) / len(w) for k, w in total.items() if w}


def main():
    tracks = load_tracks()
    print(f"{len(tracks)} enemy tracks from {RECORD}")
    if len(tracks) < 20:
        print("Not enough data, play a few rounds with the bot first.")
        return
    games = sorted({sp for sp, _ in tracks})
    random.Random(0).shuffle(games)
    review = set(games[:max(1, len(games) * 3 // 10)])
    learn = [s for s in tracks if s[0] not in review]
    verify = [s for s in tracks if s[0] in review] or learn
    print(f"{len(games)} rounds: {len(games) - len(review)} for tuning, {len(review)} for checking")
    top = None
    for alpha, beta in COMBOS:
        w = rate(learn, alpha, beta)
        cut = sum(w[h] for h in HORIZONS if h in w) / max(sum(h in w for h in HORIZONS), 1)
        print(f"alpha {alpha:.2f} beta {beta:.2f} | error in tiles: " + ", ".join(f"{h} s: {w.get(h, 0):.2f}" for h in HORIZONS))
        if top is None or cut < top[0]:
            top = (cut, alpha, beta)
    old = json.loads(PARAMS.read_text()) if PARAMS.exists() else [0.65, 0.15]
    new_w, old_w = rate(verify, top[1], top[2]), rate(verify, *old)
    for name, w in (("so_far", old_w), ("new", new_w)):
        print(f"Check {name}: after 0.7 s walking {w.get('walks', 0):.2f}, standing {w.get('stands', 0):.2f}, turning {w.get('turns', 0):.2f} tiles")
    if new_w.get(0.7, 99) <= old_w.get(0.7, 99):
        PARAMS.write_text(json.dumps([top[1], top[2]]))
        backup(PARAMS, "tracking", {"alpha": top[1], "beta": top[2], "error_0_7": round(new_w.get(0.7, 0), 3)})
        print(f"Adopted: alpha {top[1]} beta {top[2]}. Applies from the next bot start.")
    else:
        print("New setting was not better in the check rounds, keeping the old one.")


if __name__ == "__main__":
    main()
