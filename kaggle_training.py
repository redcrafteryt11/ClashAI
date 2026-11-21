import os, shutil, subprocess, sys, tarfile
from pathlib import Path
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ultralytics"])
from ultralytics import YOLO

work = Path("/tmp/data")
package = next(Path("/kaggle/input").rglob("*.bin"), None)
if package:
    print("Unpacking", package, flush=True)
    with tarfile.open(package) as t:
        t.extractall(work)
    print("Unpacked", flush=True)
else:
    source = next(Path("/kaggle/input").rglob("data.yaml")).parent
    print("Copying", source, flush=True)
    shutil.copytree(source, work, dirs_exist_ok=True)
os.chdir(work)
small, big = Path("small.txt").exists(), Path("big.txt").exists()
start = "yolo11n.pt" if small else "yolo11m.pt" if big else "start.pt"
model = YOLO(start)
print("Model:", start, flush=True)
settings = dict(epochs=300, patience=40, time=11.0, lr0=0.001, mosaic=0.6, mixup=0.1, close_mosaic=15, save_period=10) if big else dict(epochs=120 if small else 60, patience=15, lr0=0.0005, mosaic=0.4)
model.train(data=str(work / "data.yaml"), imgsz=640, batch=32, scale=0.3, device=[0, 1], optimizer="AdamW", fliplr=0.0, workers=4, project="/kaggle/working", name="run", exist_ok=True, **settings)
shutil.copy("/kaggle/working/run/weights/best.pt", "/kaggle/working/best.pt")
shutil.copy("/kaggle/working/run/weights/last.pt", "/kaggle/working/last.pt")
print("Done: download best.pt and last.pt on the right under Output")
