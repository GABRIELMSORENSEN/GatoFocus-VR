import hashlib
import os
import runpy
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = runpy.run_path(str(ROOT/'gatofocus/__init__.py'))['__version__']
BUILD = Path(os.environ.get('GATOFOCUS_BUILD_ROOT', str(ROOT/'build-output'))).resolve()
BUILD.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(ROOT / "scripts/setup.py")], check=True, cwd=ROOT)
subprocess.run([str(ROOT / "scripts/build_native.cmd")], check=True, cwd=ROOT)
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
                "--onefile", "--distpath", str(BUILD/"dist"), "--workpath", str(BUILD/"work"), "--specpath", str(BUILD),
                "--name", "GatoFocusVR", "--icon", str(ROOT/"assets/gatofocus.ico"),
                "--add-data", str(ROOT/"models")+";models", "--add-data", str(ROOT/"assets")+";assets",
                "--add-data", str(ROOT/"LICENSE")+";.", "--add-data", str(ROOT/"THIRD_PARTY_NOTICES.md")+";.",
                "--add-data", str(ROOT/"vendor/openvr/LICENSE")+";licenses/openvr",
                "--add-binary", str(ROOT/"runtime/gatofocus_capture.dll")+";runtime",
                "--add-binary", str(ROOT/"runtime/openvr_api.dll")+";runtime",
                "--collect-all", "customtkinter", "--collect-all", "onnxruntime",
                "--collect-all", "windows_capture",
                "--collect-all", "mediapipe",
                "--copy-metadata", "numpy", "--copy-metadata", "onnxruntime",
                "--copy-metadata", "opencv-contrib-python", "--copy-metadata", "opencv-python",
                "--copy-metadata", "windows-capture",
                "--copy-metadata", "customtkinter", "--copy-metadata", "Pillow",
                "--copy-metadata", "psutil", str(ROOT/"main.py")], check=True, cwd=ROOT)
release = BUILD / "release"
release.mkdir(exist_ok=True)
artifact = release / f"GatoFocusVR-{VERSION}-Windows-x64.exe"
shutil.copy2(BUILD/'dist/GatoFocusVR.exe', artifact)
for name in ('README.md','LICENSE','THIRD_PARTY_NOTICES.md'):
    shutil.copy2(ROOT/name, release/name)
(release/'SHA256SUMS.txt').write_text(hashlib.sha256(artifact.read_bytes()).hexdigest()+'  '+artifact.name+'\n')
print(artifact)
