import shutil
import sys
from pathlib import Path
from ultralytics import YOLO
from crki.onnx_fix import directml_zurueck

quellen = {"alt": "daten/training/vorher.pt", "letztes": "daten/training/lauf/weights/last.pt"}
art = next((a for a in quellen if a in sys.argv), None)
quelle = Path(quellen.get(art, "daten/training/lauf/weights/best.pt"))
halb = "fp16" in sys.argv
try:
    onnx = YOLO(str(quelle)).export(format="onnx", imgsz=(640, 480), nms=True, half=halb, device=0 if halb else "cpu")
except Exception as fehler:
    print("FP16-Export ging nicht, nehme FP32:", fehler)
    onnx = YOLO(str(quelle)).export(format="onnx", imgsz=(640, 480), nms=True)
Path("daten/modell").mkdir(parents=True, exist_ok=True)
shutil.copy(onnx, "daten/modell/einheiten.onnx")
directml_zurueck()
print(f"Fertig: {quelle} ist eingesetzt")
