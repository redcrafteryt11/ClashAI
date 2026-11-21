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
small = Path("small.txt").exists()
model = YOLO("yolo11n.pt" if small else "start.pt")
print("Model:", "YOLO11n new" if small else "continued", flush=True)
model.train(data=str(work / "data.yaml"), imgsz=640, epochs=120 if small else 60, patience=15, batch=32, mosaic=0.4, scale=0.3, device=[0, 1], optimizer="AdamW", lr0=0.0005, fliplr=0.0, workers=4, project="/kaggle/working", name="run", exist_ok=True)
shutil.copy("/kaggle/working/run/weights/best.pt", "/kaggle/working/best.pt")
shutil.copy("/kaggle/working/run/weights/last.pt", "/kaggle/working/last.pt")
print("Done: download best.pt and last.pt on the right under Output")
