import os, shutil, subprocess, sys, tarfile
from pathlib import Path
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ultralytics"])
import torch
from ultralytics import YOLO

kaggle = Path("/kaggle/input").exists()
here = Path.cwd()
out = Path("/kaggle/working") if kaggle else here / "output"
hours = next((float(a) for a in sys.argv[1:] if a.replace(".", "", 1).isdigit()), 11.0)
work = Path("/tmp/data")
package = next((Path("/kaggle/input") if kaggle else here).rglob("*.bin"), None)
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
gpus = list(range(torch.cuda.device_count()))
memory = torch.cuda.get_device_properties(0).total_memory / 1e9
batch = 64 if len(gpus) == 1 and memory > 30 else 32
if Path("teacher.txt").exists():
    batch //= 2
print(f"GPUs: {len(gpus)} x {torch.cuda.get_device_name(0)}, {memory:.0f} GB, batch {batch}, max {hours} h", flush=True)
small, big, teacher = Path("small.txt").exists(), Path("big.txt").exists(), Path("teacher.txt").exists()
big = big or teacher
start = "yolo11x.pt" if teacher else "yolo11n.pt" if small else "yolo11m.pt" if big else "start.pt"
model = YOLO(start)
print("Model:", start, flush=True)
settings = dict(epochs=300, patience=40, time=hours, lr0=0.001, mosaic=0.6, mixup=0.1, close_mosaic=15, save_period=10) if big else dict(epochs=120 if small else 60, patience=15, lr0=0.0005, mosaic=0.4)
model.train(data=str(work / "data.yaml"), imgsz=640, batch=batch, scale=0.3, device=gpus if len(gpus) > 1 else 0, optimizer="AdamW", fliplr=0.0, workers=min(8, os.cpu_count()), project=str(out), name="run", exist_ok=True, **settings)
shutil.copy(out / "run/weights/best.pt", out / "best.pt")
shutil.copy(out / "run/weights/last.pt", out / "last.pt")
print("Done: download best.pt and last.pt from", out)
