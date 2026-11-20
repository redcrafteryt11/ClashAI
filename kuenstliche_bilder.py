import random
import sys
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np

ORDNER = Path("daten/datensatz")
HINTERGRUND = Path("daten/hintergruende")
ANZAHL = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 6000
LUECKE = 20000


def gruppen():
    namen = sorted(int(p.stem) for p in (ORDNER / "images").glob("17*.jpg") if p.stem.isdigit())
    teile, aktuell = [], []
    for n in namen:
        if aktuell and n - aktuell[-1] > LUECKE:
            teile.append(aktuell)
            aktuell = []
        aktuell.append(n)
    return teile + [aktuell]


def hintergruende():
    HINTERGRUND.mkdir(parents=True, exist_ok=True)
    fertig = []
    for i, gruppe in enumerate(g for g in gruppen() if len(g) >= 40):
        for j in range(0, len(gruppe) - 39, 200):
            ziel = HINTERGRUND / f"{gruppe[j]}.jpg"
            if not ziel.exists():
                teil = gruppe[j:j + 200][::max(1, len(gruppe[j:j + 200]) // 40)]
                bilder = [cv2.imread(str(ORDNER / "images" / f"{n}.jpg")) for n in teil]
                bilder = [b for b in bilder if b is not None and b.shape == bilder[0].shape]
                cv2.imwrite(str(ziel), np.median(np.stack(bilder), axis=0).astype(np.uint8))
            fertig.append(ziel)
    eigene = [cv2.imread(str(p)) for p in fertig]
    H, W = eigene[0].shape[:2]
    fremde = []
    for p in sorted((KATACR / "backgrounds").glob("*.jpg")):
        b = cv2.imread(str(p))
        h, w = b.shape[:2]
        hoehe = int(w * H / W)
        oben = (h - hoehe) // 2
        fremde.append(cv2.resize(b[oben:oben + hoehe], (W, H)))
    print(f"{len(eigene)} eigene und {len(fremde)} KataCR-Hintergründe")
    return eigene, fremde


KATACR = Path("daten/katacr")
QUELLE_BREITE = 568
SONDER = {"goblin-brawler": "brawler", "elixir-golem-big": "elixir_golem_large", "elixir-golem-mid": "elixir_golem_medium", "mini-pekka": "minipekka", "phoenix-big": "phoenix_large"}
DEKO = ("background-items", "emote", "axe", "dirt", "bomb", "evolution-symbol", "ice-spirit-evolution-symbol", "skeleton-king-skill")


def klasse(ordner):
    from crki.sehen.klassen_neu import NAMEN
    name = SONDER.get(ordner, ordner.removesuffix("-evolution").replace("-", "_"))
    return NAMEN.index(name) if name in NAMEN else None


def figuren():
    sammlung, deko = defaultdict(list), []
    for ordner in sorted(p for p in KATACR.iterdir() if p.is_dir()):
        k = klasse(ordner.name)
        if k is None and ordner.name not in DEKO:
            continue
        for datei in ordner.glob("*.png"):
            bild = cv2.imread(str(datei), cv2.IMREAD_UNCHANGED)
            if bild is None or bild.ndim != 3 or bild.shape[2] != 4:
                continue
            (deko if k is None else sammlung[k]).append(bild)
    from crki.sehen.klassen_neu import NAMEN
    eigene = 0
    for ordner in sorted(p for p in Path("daten/eigene_figuren").glob("*") if p.is_dir() and p.name in NAMEN):
        for datei in ordner.glob("*.png"):
            bild = cv2.imread(str(datei), cv2.IMREAD_UNCHANGED)
            if bild is not None and bild.ndim == 3 and bild.shape[2] == 4:
                sammlung[NAMEN.index(ordner.name)] += [bild] * 3
                eigene += 1
    print(f"{sum(map(len, sammlung.values()))} Figuren aus {len(sammlung)} Klassen, davon {eigene} aus deinen Spielen, {len(deko)} Deko-Teile")
    return sammlung, deko


def zuschneiden(bild):
    ys, xs = np.nonzero(bild[..., 3] > 30)
    if len(xs) == 0:
        return None
    return bild[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def setzen(ziel, figur, x, y):
    h, w = figur.shape[:2]
    a = figur[..., 3:4].astype(np.float32) / 255
    ziel[y:y + h, x:x + w] = ziel[y:y + h, x:x + w] * (1 - a) + figur[..., :3].astype(np.float32) * a


def vorbereiten(figur, W):
    s = W / QUELLE_BREITE * random.uniform(0.9, 1.1)
    figur = cv2.resize(figur, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
    farbe = figur[..., :3].astype(np.float32) * random.uniform(0.9, 1.1) + random.uniform(-8, 8)
    figur[..., :3] = np.clip(farbe, 0, 255).astype(np.uint8)
    return zuschneiden(figur)


def bauen(hintergrund, sammlung, deko, klassen, gewichte):
    bild = hintergrund.astype(np.float32).copy()
    H, W = bild.shape[:2]
    plan = []
    for _ in range(random.randint(0, 3)):
        plan.append((None, random.choice(deko)))
    for k in random.choices(klassen, gewichte, k=random.randint(3, 14)):
        plan.append((k, random.choice(sammlung[k])))
    teile = []
    for k, figur in plan:
        figur = vorbereiten(figur.copy(), W)
        if figur is None:
            continue
        h, w = figur.shape[:2]
        if h >= H * 0.5 or w >= W * 0.6 or h < 4 or w < 4:
            continue
        x = random.randint(0, W - w)
        y = random.randint(int(H * 0.04), int(H * 0.88) - h)
        teile.append((y + h, k, figur, x, y))
    labels = []
    for _, k, figur, x, y in sorted(teile, key=lambda t: t[0]):
        setzen(bild, figur, x, y)
        if k is not None:
            h, w = figur.shape[:2]
            labels.append(f"{k} {(x + w / 2) / W:.6f} {(y + h / 2) / H:.6f} {w / W:.6f} {h / H:.6f}")
    return bild.astype(np.uint8), labels


def main():
    random.seed(1)
    eigene, fremde = hintergruende()
    sammlung, deko = figuren()
    klassen = sorted(sammlung)
    hog = {"hog_rider", "musketeer", "cannon", "ice_golem", "ice_spirit", "skeleton", "the_log", "fireball"}
    from crki.sehen.klassen_neu import NAMEN
    gewichte = [3.0 if NAMEN[k] in hog else 1.0 for k in klassen]
    liste = []
    for i in range(ANZAHL):
        if random.random() < 0.5:
            hintergrund = random.choices(eigene, [1] * (len(eigene) - 4) + [3] * 4)[0]
        else:
            hintergrund = random.choice(fremde)
        bild, labels = bauen(hintergrund, sammlung, deko, klassen, gewichte)
        name = f"syn_{i:05d}"
        cv2.imwrite(str(ORDNER / "images" / f"{name}.jpg"), bild, [cv2.IMWRITE_JPEG_QUALITY, 90])
        (ORDNER / "labels" / f"{name}.txt").write_text("\n".join(labels))
        liste.append(name)
        if i % 500 == 0:
            print(f"  {i}/{ANZAHL}")
    (ORDNER / "kuenstlich.txt").write_text("\n".join(liste))
    print(f"Fertig: {ANZAHL} Bilder, jetzt python trainieren.py")


if __name__ == "__main__":
    main()
