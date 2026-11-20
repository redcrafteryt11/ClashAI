from crki.sehen.layout import SLOTS

X0, X_PRO = 43, 29.0
FLUSS_Y, Y_PRO = 474, 24.4
KARTE_Y = 960


def feld_zu_pixel(x, y):
    return round(X0 + x * X_PRO), round(FLUSS_Y + (y - 16) * Y_PRO)


def pixel_zu_feld(px, py):
    return (px - X0) / X_PRO, 16 + (py - FLUSS_Y) / Y_PRO


def slot_pixel(slot):
    x0, x1 = SLOTS[slot]
    return (x0 + x1) // 2, KARTE_Y
