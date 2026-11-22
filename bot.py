import ctypes
from collections import Counter
import os
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import cv2
import numpy as np
from crki.arena import tile_to_pixel, slot_pixel
from crki.dataset import Collector
from crki.deck import CARDS as DECK_CARDS, NAME as DECK_NAME
from crki.vision.card_names import readable, to_card
from crki.emulator.window import DEVICE, WindowImage, fullscreen
from crki.emulator.gpg import Emulator
from crki.emulator.mouse import Mouse
from crki.brain.general import decide, defend
from crki.brain.counter import graveyard_reserved, giant_placed, counter_move
from crki.brain.plan import FULL, HEALTH, adjust, check_value, idle
from crki.brain.spell import verify as check_spell
from crki.brain.replay_brain import MODEL, ReplayDecider
from crki.brain.rules import State
from crki.cards import all_cards
from crki.learn import outcome, store
from crki.metrics import Metrics
from crki.timings import log_timing
from crki.world.threat import Threats
from crki.vision.units import UnitDetector
from crki.vision.hand import HandDetector, elixir
from crki.world.observer import EnemyObserver
from crki.world.own_units import OwnTracker
from crki.world.enemy import Enemy
from crki.world.enemy_track import EnemyTracker

F9, F10 = 0x78, 0x79


def tower_bars(image):
    scores = []
    for x0, x1 in ((100, 195), (415, 510)):
        a = image[138:162, x0:x1].astype(int)
        scores.append(int(((a[:, :, 2] > 170) & (a[:, :, 1] < 90) & (a[:, :, 0] < 110)).sum()))
    return scores


def own_tower_hp(image):
    hp = []
    for x0, x1 in ((120, 194), (435, 509)):
        a = image[652:676, x0:x1].astype(int)
        r, g, b = a[:, :, 2], a[:, :, 1], a[:, :, 0]
        fill = (b > 185) & (g > 145) & (r < 135)
        empty = (b > 80) & (b < 120) & (g > 58) & (g < 88) & (r > 35) & (r < 75)
        best = max(range(a.shape[0] - 4), key=lambda y: empty[y:y + 5].sum())
        n = int((fill[best:best + 5].sum(axis=0) >= 3).sum()), int((empty[best:best + 5].sum(axis=0) >= 3).sum())
        hp.append(n[0] / (n[0] + n[1]) if n[0] + n[1] >= 35 else 1.0)
    return hp


def is_bogus(e):
    if e.own or e.name not in all_cards():
        return False
    if e.y < 3.0 or any(x0 <= e.x <= x1 and (3.0 <= e.y <= 7.5 or 21.0 <= e.y <= 25.0) for x0, x1 in ((1.5, 6.0), (12.0, 16.5))) or 6.5 <= e.x <= 11.5 and e.y >= 25.0:
        return True
    return all_cards()[e.name].building and e.y >= 16.5 and e.name != "GoblinDrill"
keycode = ctypes.windll.user32.GetAsyncKeyState
PAUSE = 0.15
MAX_AGE = 0.15
MAX_AGE_ACTION = 0.4
WINDOW = "ClashRoyaleKI Bot"
MOVES = "data/debug/moves"
SPAWNS = {"Skeletons", "Goblins", "SpearGoblins", "Bats", "FireSpirits", "Barbarians", "AngryBarbarians"}


def crop_bounds(raw, old):
    cols = np.where(raw.max(axis=(0, 2)) > 20)[0]
    if len(cols) and 550 <= cols[-1] + 1 - cols[0] <= 700:
        return int(cols[0]), int(cols[-1]) + 1
    return old


def hide_from_capture(caption):
    hwnd = ctypes.windll.user32.FindWindowW(None, caption)
    return bool(hwnd) and bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x11))


def pressed(code):
    return keycode(code) & 1


def draw(image, detected, move, active, enemy, elix):
    display = image.copy()
    for e, box, _ in detected:
        color = (255, 120, 0) if e.own else (0, 0, 255)
        cv2.rectangle(display, box[:2], box[2:], color, 2)
        cv2.putText(display, e.name, (box[0], box[1] - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
    if move:
        cv2.circle(display, tile_to_pixel(move.x, move.y), 12, (0, 255, 255), 3)
        cv2.putText(display, move.card, (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.putText(display, f"Bot {'ON' if active else 'OFF'}  Elixir {elix}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if active else (0, 0, 255), 2)
    cv2.putText(display, f"Enemy ~{enemy.elixir:.1f}  Hand: {enemy.hand or '?'}", (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    return display


def main():
    emu = Emulator()
    emu.connect()
    source = WindowImage()
    mouse = Mouse()
    left, right = 656, 1264
    f = (right - left) / 608
    hand_detector, detector = HandDetector({to_card(k)[0] for k in DECK_CARDS}), UnitDetector()
    replay = ReplayDecider() if MODEL.exists() else None
    print('Brain:', f'Replay brain ({DECK_NAME})' if replay else 'Regeln')
    enemy = Enemy()
    os.makedirs(MOVES, exist_ok=True)
    pressed(F9), pressed(F10)
    print("F9 = bot on/off, F10 = quit")
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
    z = {"active": False, "move": None, "detected": [], "elix": 0.0, "enemy": enemy, "ms": 0, "image": None, "end": False, "action": None, "done_queue": [], "nr": 0, "cards_now": [], "goals": {}, "threats": Threats(), "left": left, "f": f}
    metrics = Metrics()

    def act():
        while not z["end"]:
            a = z["action"]
            if not a:
                time.sleep(0.003)
                continue
            move = a["move"]
            age = time.time() - a["frame_time"]
            goals = z["goals"]
            if age > MAX_AGE_ACTION or move.card not in z["cards_now"] or (move.goal >= 0 and move.goal not in goals):
                if move.goal >= 0:
                    z["threats"].release(move.goal)
                metrics.record("discarded", age * 1000)
                z["action"] = None
                continue
            slot = z["cards_now"].index(move.card)
            sx, sy = slot_pixel(slot)
            zx, zy = tile_to_pixel(move.x, move.y)
            duration = mouse.place_card(z["left"] + round(sx * z["f"]), sy, z["left"] + round(zx * z["f"]), zy)
            metrics.record("input", duration)
            metrics.record("frame_to_card", (time.time() - a["frame_time"]) * 1000)
            reaction = f" | reaction {1000 * (time.time() - goals[move.goal]):.0f} ms" if move.goal in goals else ""
            z["verify"] = (move.card, a["elix"], time.time())
            z["aktion_end"] = time.time()
            z["done_queue"].append((move, time.time(), a))
            if move.card == "Giant":
                giant_placed(move.x, move.y)
            z["action"] = None
            print(readable(f"{a['elix']:>4} elixir | {move.card} -> ({move.x:.1f}, {move.y:.1f}) | {move.reason} | {duration:.0f} ms{reaction}"))

    def think():
        last, last_move = time.time(), 0.0
        obs, track, collector = EnemyObserver(z["enemy"]), OwnTracker(), Collector()
        etrack, answered = EnemyTracker(), z["threats"]
        last_nr = -1
        helper = ThreadPoolExecutor(max_workers=1)
        waiting_for = []
        while not z["end"]:
            image, frame_time, frame_nr = z["image"], z.get("frame_time", 0.0), z["nr"]
            if image is None or frame_nr == last_nr:
                time.sleep(0.003)
                continue
            last_nr = frame_nr
            t = time.time()
            if z.get("new"):
                z["enemy"], z["move"], z["new"] = Enemy(), None, False
                obs, track = EnemyObserver(z["enemy"]), OwnTracker()
                etrack, z["threats"] = EnemyTracker(), Threats()
                answered = z["threats"]
            while z["done_queue"]:
                move, when, a = z["done_queue"].pop(0)
                last_move = when
                if move.card in all_cards() and all_cards()[move.card].spell:
                    z.setdefault("zones", []).append((move.x, move.y, when))
                track.placed(move.card, move.x, move.y)
                if replay:
                    replay.remember(move.card, move.x, move.y, a["game_time"], True)
                z["verify"] = (move.card, a["elix"], when)
                waiting_for.append((move.card, move.x, move.y, when))
                cv2.imwrite(f"{MOVES}/{int(when * 1000)}_{move.card}.jpg", draw(a["image"], a["detected"], move, True, z["enemy"], a["elix"]))
            z["enemy"].tick(t - last)
            last = t
            t0 = time.time()
            future = helper.submit(hand_detector.hand, image)
            raw_early = detector.detect(image) if z.get("battle") else None
            if raw_early is not None:
                metrics.record("units", (time.time() - t0) * 1000)
            cards = future.result()
            z["cards_now"] = [k[0] for k in cards]
            metrics.record("hand_and_units", (time.time() - t0) * 1000)
            if sum(k[0] is not None for k in cards) < 2:
                if z.get("battle"):
                    z.setdefault("gone", time.time())
                    if time.time() - z["gone"] < 3:
                        time.sleep(0.05)
                        continue
                    hand_detector.new_game()
                    z["tower_gone"], z["tower_empty"] = [False, False], [0.0, 0.0]
                    z["enemy_cards"] = Counter()
                    if replay:
                        z["evaluate"] = (list(replay.moves), time.time())
                        replay.new_game()
                if z.get("evaluate"):
                    moves, since = z["evaluate"]
                    win = outcome(image)
                    if win is not None or time.time() - since > 15:
                        z.pop("evaluate")
                        if store(moves, win, image):
                            print(f"Game saved: {'win' if win else 'loss' if win is False else 'result unclear'}, {sum(x['side'] == 0 for x in moves)} own moves")
                z["detected"], z["elix"], z["battle"] = [], 0.0, False
                time.sleep(0.2)
                continue
            z.pop("gone", None)
            if not z.get("battle"):
                z["start"] = time.time()
                if z.get("evaluate"):
                    moves, _ = z.pop("evaluate")
                    if store(moves, outcome(image), image):
                        print(f"Game saved: result unclear, {sum(x['side'] == 0 for x in moves)} own moves")
            z["battle"] = True
            game_time = time.time() - z["start"]
            detector.own_units = {k[0] for k in hand_detector.deck}
            z["hand"] = [(k[0] or "?") + (f" ({k[3]})" if k[3] else "") for k in cards]
            raw_detected = raw_early if raw_early is not None else detector.detect(image)
            t0 = time.time()
            collector.store(image, raw_detected)
            z["images"] = collector.count
            detected = [t for t in track.assign(raw_detected) if not is_bogus(t[0])]
            enemy_counts = z.setdefault("enemy_cards", Counter())
            if sum(enemy_counts.values()) >= 12 and len(enemy_counts) > 8:
                deck = {n for n, _ in enemy_counts.most_common(8)} | SPAWNS
                detected = [t for t in detected if t[0].own or t[0].spell or t[0].name in deck or t[2] >= 0.9]
            units = [e for e, _, _ in detected]
            raw_units = units
            stable = etrack.update(units, [c for _, _, c in detected])
            z["goals"] = {s.id: s.first for s in stable}
            HEALTH.update(stable, time.time())
            for w in list(waiting_for):
                card, wx, wy, when = w
                if time.time() - when > 3.0:
                    waiting_for.remove(w)
                elif any(e.own and e.name == card and abs(e.x - wx) < 3 and abs(e.y - wy) < 3 for e in units):
                    log_timing(card, frame_time - when, ((wx - 9.0) ** 2 + (wy - 29.0) ** 2) ** 0.5)
                    waiting_for.remove(w)
            units = [e for e in units if e.own or e.spell] + [s.unit for s in stable]
            for name, gx, gy in obs.update(detected, {s[0] for s in track.tracks}):
                print(readable(f"         Enemy plays {name}, now has ~{z['enemy'].elixir:.1f} elixir"))
                enemy_counts[name] += 1
                if replay:
                    replay.remember(name, gx, gy, game_time, False)
            elix = elixir(image)
            metrics.record("tracking", (time.time() - t0) * 1000)
            z["detected"], z["elix"], z["ms"], z["detected_image"] = detected, elix, int((time.time() - t) * 1000), image
            if z.get("verify") and time.time() - z["verify"][2] > 0.6:
                card_old, elix_old, _ = z.pop("verify")
                if card_old in [k[0] for k in cards]:
                    print(readable(f"         {card_old} was not placed, retrying"))
                    last_move = 0.0
            duration_ms = (time.time() - t) * 1000
            metrics.record("loop", duration_ms)
            metrics.record("frame_age", (time.time() - frame_time) * 1000)
            if text := metrics.report():
                print(text)
            if z["active"] and not z["action"] and not z["done_queue"] and frame_time > z.get("aktion_end", 0.0) + PAUSE and time.time() - frame_time < MAX_AGE + duration_ms / 1000:
                t0 = time.time()
                gone, empty = z.setdefault("tower_gone", [False, False]), z.setdefault("tower_empty", [0.0, 0.0])
                for i, w in enumerate(tower_bars(image)):
                    if w >= 15:
                        empty[i] = 0.0
                    elif not empty[i]:
                        empty[i] = frame_time
                    elif frame_time - empty[i] > 3.0:
                        gone[i] = True
                state = State(elix, [k[0] for k in cards if k[2]], z["enemy"], units, 0 if gone[0] else 1, 0 if gone[1] else 1, tuple(own_tower_hp(image)))
                move = counter_move(state, stable, answered, raw_units)
                if move:
                    pass
                elif replay:
                    danger = any(not e.own and e.name in all_cards() and all_cards()[e.name].targets_buildings and e.y >= 12 for e in units)
                    emergency = check_value(defend(state), state, stable)
                    across = any(not e.own and e.y >= 17 for e in units)
                    move = emergency if emergency and (danger or across) else adjust(replay.decide(state, game_time, offense=not danger), state)
                    if not move and state.elixir >= FULL:
                        move = idle(state)
                else:
                    move = decide(state)
                if move and move.reason.startswith("Replay") and move.card == "Graveyard":
                    move = None
                if move and move.reason.startswith("Replay") and move.card not in ("Graveyard", "Giant") and graveyard_reserved(state) and state.elixir - all_cards()[move.card].cost < 5:
                    move = None
                move = check_spell(move, units)
                zones = [q for q in z.get("zones", []) if time.time() - q[2] < 2.5]
                z["zones"] = zones
                if move and move.card in all_cards() and all_cards()[move.card].spell and any(abs(move.x - qx) < 3.5 and abs(move.y - qy) < 3.5 for qx, qy, _ in zones):
                    move = None
                if move and z.get("verify") and move.card == z["verify"][0]:
                    move = None
                metrics.record("decision", (time.time() - t0) * 1000)
                z["move"] = move
                if move:
                    last_move = time.time()
                    z["action"] = {"move": move, "frame_time": frame_time, "elix": elix, "game_time": game_time, "image": image, "detected": detected}

    threading.Thread(target=think, daemon=True).start()
    threading.Thread(target=act, daemon=True).start()
    while not pressed(F10):
        if pressed(F9):
            z["active"], z["new"] = not z["active"], True
            print("Bot", "ON" if z["active"] else "OFF")
        t0 = time.time()
        raw = source.screenshot()
        if raw is None:
            continue
        metrics.record("capture", (time.time() - t0) * 1000)
        left, right = crop_bounds(raw, (left, right))
        f = (right - left) / 608
        z["left"], z["f"] = left, f
        image = fullscreen(raw[:, left:right])
        z["image"], z["frame_time"], z["nr"] = image, time.time(), z["nr"] + 1
        display = draw(z.get("detected_image", image) if z.get("battle") and os.environ.get("CRKI_DISPLAY") == "exact" else image, z["detected"], z["move"], z["active"], z["enemy"], z["elix"])
        cv2.putText(display, "Hand: " + ", ".join(z.get("hand", [])), (10, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
        cv2.putText(display, f"{'battle' if z.get('battle') else 'no battle'}  think: {z['ms']} ms  images: {z.get('images', 0)}", (10, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.imshow(WINDOW, display)
        cv2.waitKey(1)
        if not z.get("hidden"):
            z["hidden"] = hide_from_capture(WINDOW)
            if z["hidden"]:
                cv2.resizeWindow(WINDOW, 405, 720)
                print("Bot window is hidden from capture")
    z["end"] = True
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
