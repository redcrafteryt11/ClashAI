import sys
import time
import numpy as np
from crki.arena import tile_to_pixel, slot_pixel
from crki.deck import CARDS
from crki.emulator.window import WindowImage, fullscreen
from crki.emulator.mouse import Mouse
from crki.vision.hand import HandDetector, elixir
from crki.vision.card_names import to_card

ATTEMPTS = int(sys.argv[1]) if len(sys.argv) > 1 else 10
METHODS = tuple(sys.argv[2:]) or ("drag", "mid", "fast", "tap")


def crop_bounds(raw):
    cols = np.where(raw.max(axis=(0, 2)) > 20)[0]
    if len(cols) and 550 <= cols[-1] + 1 - cols[0] <= 700:
        return int(cols[0]), int(cols[-1]) + 1
    return 656, 1264


def get_image(source):
    raw = None
    while raw is None:
        raw = source.screenshot()
    left, right = crop_bounds(raw)
    return fullscreen(raw[:, left:right]), left, (right - left) / 608


def main():
    source, mouse = WindowImage(), Mouse()
    hand = HandDetector({to_card(k)[0] for k in CARDS})
    print(f"Start Training Camp. Each method places the card from slot 1 behind the king {ATTEMPTS} times.")
    input("Press Enter to start")
    outcome = {}
    for kind in METHODS:
        hits, timings = 0, []
        for _ in range(ATTEMPTS):
            while True:
                image, left, f = get_image(source)
                if elixir(image) >= 7:
                    break
                time.sleep(0.3)
            prev = hand.hand(image)[0][0]
            sx, sy = slot_pixel(0)
            zx, zy = tile_to_pixel(9.0, 27.5)
            timings.append(mouse.place_card(left + round(sx * f), sy, left + round(zx * f), zy, kind))
            time.sleep(0.7)
            afterwards = hand.hand(get_image(source)[0])[0][0]
            hits += prev is not None and afterwards != prev
        outcome[kind] = (hits, sum(timings) / len(timings))
        print(f"{kind:<8} {hits}/{ATTEMPTS} placed, avg {outcome[kind][1]:.0f} ms")
    top = min((a for a in METHODS if outcome[a][0] == ATTEMPTS), key=lambda a: outcome[a][1], default=None)
    if top:
        print(f"\nFastest reliable method: {top}. Default is fast, other method via $env:CRKI_INPUT=\"{top}\"")
    else:
        print("\nNo method passed every attempt, stick with drag.")


if __name__ == "__main__":
    main()
