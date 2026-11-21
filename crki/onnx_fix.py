import subprocess
import sys


def directml_fallback():
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "onnxruntime", "onnxruntime-directml"])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "onnxruntime-directml"])
    print("GPU runtime for the bot restored")
