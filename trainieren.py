import json
import random
import time
import sys
import shutil
from pathlib import Path
from ultralytics import YOLO
from crki.sehen.klassen_neu import NAMEN
from crki.onnx_fix import directml_zurueck

ORDNER = Path("daten/datensatz").resolve()
ZIEL = Path("daten/modell")
TRAIN = Path("daten/training").resolve()


def nach_spielen(namen):
    zeit = sorted((n for n in namen if n.isdigit()), key=int)
    rest = [n for n in namen if not n.isdigit()]
    spiele, aktuell = [], []
    for n in zeit:
        if aktuell and int(n) - int(aktuell[-1]) > 60000:
            spiele.append(aktuell)
            aktuell = []
        aktuell.append(n)
    if aktuell:
        spiele.append(aktuell)
    gruppen = spiele + [[n] for n in rest]
    random.Random(0).shuffle(gruppen)
    return [n for g in gruppen for n in g]


def aufteilen():
    namen = (ORDNER / "geprueft.txt").read_text().split()
    test_namen = {p.stem for p in Path("daten/arenatest/images").glob("*.jpg")}
    namen = sorted(set(n for n in namen if (ORDNER / "images" / f"{n}.jpg").exists() and n not in test_namen))
    namen = nach_spielen(namen)
    test = max(1, len(namen) // 10)
    extra = []
    for liste in ("katacr.txt", "automatisch.txt"):
        datei = ORDNER / liste
        if datei.exists():
            namen_liste = [n for n in datei.read_text().split() if (ORDNER / "images" / f"{n}.jpg").exists()]
            extra += namen_liste
    kuenstlich_datei = ORDNER / "kuenstlich.txt"
    if kuenstlich_datei.exists():
        kuenstlich = [n for n in kuenstlich_datei.read_text().split() if (ORDNER / "images" / f"{n}.jpg").exists()]
        random.Random(1).shuffle(kuenstlich)
        extra += kuenstlich[:(len(namen) - test + len(extra)) // 9]
    arena = Path("daten/arenatest").resolve()
    arena_namen = sorted(set((arena / "geprueft.txt").read_text().split())) if (arena / "geprueft.txt").exists() else []
    pruefen = [str(ORDNER / "images" / f"{n}.jpg") for n in namen[:test]] + [str(arena / "images" / f"{n}.jpg") for n in arena_namen]
    (TRAIN / "val").write_text("\n".join(pruefen))
    (TRAIN / "train").write_text("\n".join(str(ORDNER / "images" / f"{n}.jpg") for n in namen[test:] + extra))
    print(f"{len(namen) - test} eigene Trainingsbilder, {len(extra)} künstliche und KataCR, {test} + {len(arena_namen)} Arena-Testbilder")


def arenatest():
    ordner = Path("daten/arenatest").resolve()
    geprueft = ordner / "geprueft.txt"
    if not geprueft.exists():
        return
    namen = sorted(set(geprueft.read_text().split()))
    (TRAIN / "arena_val").write_text("\n".join(str(ordner / "images" / f"{n}.jpg") for n in namen))
    yaml = TRAIN / "arena.yaml"
    yaml.write_text("train: " + str(TRAIN / "arena_val") + "\nval: " + str(TRAIN / "arena_val") + "\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMEN)))
    gruen = [z for z in (TRAIN / "val").read_text().splitlines() if "arenatest" not in z] if (TRAIN / "val").exists() else []
    (TRAIN / "gruen_val").write_text("\n".join(gruen))
    gruen_yaml = TRAIN / "gruen.yaml"
    gruen_yaml.write_text("train: " + str(TRAIN / "gruen_val") + "\nval: " + str(TRAIN / "gruen_val") + "\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMEN)))
    ergebnis = []
    for name, pfad in (("vorher", TRAIN / "vorher.pt"), ("best", TRAIN / "lauf" / "weights" / "best.pt"), ("last", TRAIN / "lauf" / "weights" / "last.pt")):
        if not pfad.exists():
            continue
        a = YOLO(str(pfad)).val(data=str(yaml), imgsz=640, device=0, verbose=False, plots=False).box
        g = YOLO(str(pfad)).val(data=str(gruen_yaml), imgsz=640, device=0, verbose=False, plots=False).box if gruen else None
        ergebnis.append((name, a, g))
    print("\nModell   | Grün allein  | Nur Arena")
    for name, a, g in ergebnis:
        gruen_text = f"{g.map50:.2f} / {g.map:.2f}" if g else "-"
        print(f"{name:<8} | {gruen_text:<12} | {a.map50:.2f} / {a.map:.2f}")
        print(f"ARENA-TEST {name}: mAP50 {a.map50:.3f}, mAP50-95 {a.map:.3f}")
    best = next(((a, g) for n, a, g in ergebnis if n == "best"), None)
    datei = Path("daten/modell/modell_verlauf.json")
    verlauf = json.loads(datei.read_text()) if datei.exists() else []
    if best and not any(abs(v["arena50"] - best[0].map50) < 1e-3 and abs(v["arena5095"] - best[0].map) < 1e-3 for v in verlauf):
        verlauf.append({"name": f"Kaggle {len(verlauf)}", "datum": time.strftime("%Y-%m-%d"), "arena50": round(best[0].map50, 3), "arena5095": round(best[0].map, 3), "gruen50": round(best[1].map50, 3) if best[1] else None, "gruen5095": round(best[1].map, 3) if best[1] else None, "pruefsatz": "neu"})
        datei.write_text(json.dumps(verlauf, indent=1))
        print("Im Modell-Verlauf gespeichert, siehe py statistik.py")


def main():
    TRAIN.mkdir(parents=True, exist_ok=True)
    if "--arena" in sys.argv:
        arenatest()
        return
    aufteilen()
    daten = TRAIN / "daten.yaml"
    daten.write_text("train: " + str(TRAIN / "train") + "\nval: " + str(TRAIN / "val") + "\nnames:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(NAMEN)))
    test = "--test" in sys.argv
    neu = "--neu" in sys.argv
    vorher = TRAIN / "lauf" / "weights" / "best.pt"
    start = Path("yolo11s.pt") if neu or not vorher.exists() else TRAIN / "vorher.pt"
    if start != Path("yolo11s.pt"):
        shutil.copy(vorher, start)
        sicherung = TRAIN / "sicherungen"
        sicherung.mkdir(exist_ok=True)
        shutil.copy(vorher, sicherung / f"{time.strftime('%Y-%m-%d_%H-%M')}.pt")
        print("Trainiere das bisherige Modell weiter, das geht deutlich schneller")
    modell = YOLO(str(start))
    runden = 20 if test else 150 if start == Path("yolo11s.pt") else 40
    modell.train(data=str(daten), imgsz=640, epochs=runden, patience=20 if runden == 150 else 5, batch=16, device=0, cache="disk", optimizer="AdamW", lr0=0.0005, project=str(TRAIN), name="lauf", exist_ok=True, fliplr=0.0, workers=8)
    if test:
        print("Testlauf fertig, Modell wird NICHT vom Bot benutzt")
        return
    arenatest()
    bestes = YOLO(str(TRAIN / "lauf" / "weights" / "best.pt"))
    onnx = bestes.export(format="onnx", imgsz=640, nms=True, half=False)
    ZIEL.mkdir(parents=True, exist_ok=True)
    shutil.copy(onnx, ZIEL / "einheiten.onnx")
    directml_zurueck()
    print("Fertig: daten/modell/einheiten.onnx, bot.py nimmt es ab jetzt automatisch")


if __name__ == "__main__":
    main()
