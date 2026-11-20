import io
import json
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path
import cv2
from crki.sehen.klassen_neu import NAMEN

PROJEKTE = (
    "test-rhlsu/clash-dataset",
    "clash-olbwx/clash-d9pdh",
    "nathan-yan/clash-royale-detection-cysig",
    "angelfire/clash-royale-cylln",
)
ROH = Path("daten/roboflow")
ZIEL = Path("daten/datensatz")
EXTRA = {"mini_p": "minipekka", "mini_pekka": "minipekka", "log": "the_log", "royale_giant": "royal_giant", "x-bow": "x_bow", "xbow": "x_bow", "zappies": "zappy", "goblin_barrel": "goblin_barrel", "skeleton_army": "skeleton", "royal_hogs": "royal_hog", "wall_breakers": "wall_breaker", "rascals": "rascal_boy", "minion_horde": "minion", "three_musketeers": "musketeer", "baby_dragon": "baby_dragon", "elixir_golem": "elixir_golem_large", "phoenix": "phoenix_large", "mega_minion": "mega_minion", "bomb": None}


def abfrage(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read())


KOMPAKT = {n.replace("_", ""): n for n in NAMEN}
KOMPAKT.update({"arrow": "arrows", "log": "the_log", "minip": "minipekka", "royalegiant": "royal_giant", "elixirpump": "elixir_collector", "golemmini": "golemite", "elixirgolem": "elixir_golem_large", "goldenknight": "golden_knight", "rascalboy": "rascal_boy", "rascalgirl": "rascal_girl", "zappies": "zappy", "canon": "cannon", "minionhorde": "minion", "goblinbarrel": "goblin_barrel", "royalhogs": "royal_hog", "wallbreakers": "wall_breaker", "skeletons": "skeleton", "tornado": "tornado", "freeze": "freeze", "giantbomb": None, "cursedhog": None, "hungrydragon": None, "teslahidden": "tesla"})


def zuordnen(name):
    n = name.lower().strip().replace("-", "_").replace(" ", "_")
    if n.startswith(("card", "inh", "ac", "t_", "c_")):
        return None
    for vorsilbe in ("ally_", "enemy_", "a_", "en"):
        if n.startswith(vorsilbe):
            n = n[len(vorsilbe):]
            break
    n = n.removesuffix("_evo").replace("_", "")
    if n in KOMPAKT:
        return KOMPAKT[n]
    for kandidat in (n.removesuffix("s"), n.removesuffix("es")):
        if kandidat in KOMPAKT:
            return KOMPAKT[kandidat]
    return None


def laden(schluessel, projekt):
    ws, pr = projekt.split("/")
    info = abfrage(f"https://api.roboflow.com/{ws}/{pr}?api_key={schluessel}")
    version = max(int(v["id"].split("/")[-1]) for v in info["versions"])
    export = abfrage(f"https://api.roboflow.com/{ws}/{pr}/{version}/yolov8?api_key={schluessel}")["export"]["link"]
    ordner = ROH / pr
    if (ordner / "data.yaml").exists():
        return ordner
    with urllib.request.urlopen(export, timeout=600) as r:
        zipfile.ZipFile(io.BytesIO(r.read())).extractall(ordner)
    return ordner


def uebernehmen(ordner, kuerzel):
    import yaml
    namen = yaml.safe_load((ordner / "data.yaml").read_text())["names"]
    namen = list(namen.values()) if isinstance(namen, dict) else namen
    tabelle = {i: zuordnen(n) for i, n in enumerate(namen)}
    print("  Klassen:", ", ".join(f"{n}->{tabelle[i] or 'X'}" for i, n in enumerate(namen)))
    neu = 0
    with open(ZIEL / "geprueft.txt", "a") as liste:
        for bild in ordner.glob("*/images/*"):
            label = bild.parent.parent / "labels" / (bild.stem + ".txt")
            if not label.exists():
                continue
            zeilen = []
            for z in label.read_text().splitlines():
                t = z.split()
                if len(t) == 5 and tabelle.get(int(t[0])):
                    zeilen.append(" ".join([str(NAMEN.index(tabelle[int(t[0])])), *t[1:]]))
            if not zeilen:
                continue
            name = f"rf_{kuerzel}_{neu}"
            img = cv2.imread(str(bild))
            if img is None:
                continue
            cv2.imwrite(str(ZIEL / "images" / f"{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            (ZIEL / "labels" / f"{name}.txt").write_text("\n".join(zeilen))
            liste.write(name + "\n")
            neu += 1
    print(f"  {neu} Bilder übernommen")


def aufraeumen():
    for p in list((ZIEL / "images").glob("rf_*")) + list((ZIEL / "labels").glob("rf_*")):
        p.unlink()
    liste = ZIEL / "geprueft.txt"
    liste.write_text("".join(z + "\n" for z in liste.read_text().split() if not z.startswith("rf_")))


def main():
    if len(sys.argv) < 2:
        print("Aufruf: python roboflow_laden.py DEIN_API_KEY")
        return
    aufraeumen()
    for i, projekt in enumerate(PROJEKTE):
        print(projekt)
        try:
            uebernehmen(laden(sys.argv[1], projekt), i)
        except Exception as fehler:
            print("  übersprungen:", fehler)


if __name__ == "__main__":
    main()
