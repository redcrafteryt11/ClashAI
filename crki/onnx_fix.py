import subprocess
import sys


def directml_zurueck():
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "onnxruntime", "onnxruntime-directml"])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "onnxruntime-directml"])
    print("Grafikkarte für den Bot wieder eingerichtet")
