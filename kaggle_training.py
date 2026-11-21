import os, shutil, subprocess, sys, tarfile
from pathlib import Path
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ultralytics"])
from ultralytics import YOLO

paket = next(Path("/kaggle/input").rglob("*.bin"))
arbeit = Path("/tmp/daten")
print("Entpacke", paket, flush=True)
with tarfile.open(paket) as t:
    t.extractall(arbeit)
print("Entpackt", flush=True)
os.chdir(arbeit)
klein = Path("klein.txt").exists()
modell = YOLO("yolo11n.pt" if klein else "start.pt")
print("Modell:", "YOLO11n neu" if klein else "weitertrainieren", flush=True)
modell.train(data=str(arbeit / "daten.yaml"), imgsz=640, epochs=120 if klein else 60, patience=15, batch=32, mosaic=0.4, scale=0.3, device=[0, 1], optimizer="AdamW", lr0=0.0005, fliplr=0.0, workers=4, project="/kaggle/working", name="lauf", exist_ok=True)
shutil.copy("/kaggle/working/lauf/weights/best.pt", "/kaggle/working/best.pt")
shutil.copy("/kaggle/working/lauf/weights/last.pt", "/kaggle/working/last.pt")
print("Fertig: best.pt und last.pt rechts unter Output herunterladen")
