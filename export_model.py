import shutil
import sys
from pathlib import Path
from ultralytics import YOLO
from crki.onnx_fix import directml_fallback

sources = {"old": "data/training/before.pt", "last_item": "data/training/run/weights/last.pt"}
kind = next((a for a in sources if a in sys.argv), None)
source = Path(sources.get(kind, "data/training/run/weights/best.pt"))
half_k = "fp16" in sys.argv
try:
    onnx = YOLO(str(source)).export(format="onnx", imgsz=(640, 480), nms=True, half=half_k, device=0 if half_k else "cpu")
except Exception as error:
    print("FP16 export failed, using FP32:", error)
    onnx = YOLO(str(source)).export(format="onnx", imgsz=(640, 480), nms=True)
Path("data/model").mkdir(parents=True, exist_ok=True)
shutil.copy(onnx, "data/model/units.onnx")
directml_fallback()
print(f"Done: {source} is now active")
