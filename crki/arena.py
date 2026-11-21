from crki.vision.layout import SLOTS

X0, X_PER = 43, 29.0
RIVER_Y, Y_PER = 474, 24.4
CARD_Y = 960


def tile_to_pixel(x, y):
    return round(X0 + x * X_PER), round(RIVER_Y + (y - 16) * Y_PER)


def pixel_to_tile(px, py):
    return (px - X0) / X_PER, 16 + (py - RIVER_Y) / Y_PER


def slot_pixel(slot):
    x0, x1 = SLOTS[slot]
    return (x0 + x1) // 2, CARD_Y
