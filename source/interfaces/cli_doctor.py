import platform
import shutil
import subprocess
import sys
from pathlib import Path
from source.core.paths import DEFAULT_CSS_PATH, TYPST_LIB_DIR

def main() -> None:
  print(f"Book-Flow Environment Check ({platform.system()} {platform.release()})")
  print("-" * 55)
  all_ok = True

  # 1. Python-Version prüfen
  py_ver = sys.version.split()[0]
  if sys.version_info >= (3, 11):
    print(f"[OK]     Python {py_ver}")
  else:
    print(f"[FEHLER] Python {py_ver} (mindestens 3.11 erforderlich)")
    all_ok = False

  # 2. PyYAML prüfen
  try:
    import yaml
    print(f"[OK]     PyYAML {yaml.__version__}")
  except ImportError:
    print("[FEHLER] PyYAML nicht installiert (pip install pyyaml)")
    all_ok = False

  # 3. Typst CLI prüfen
  typst_path = shutil.which("typst")
  if typst_path:
    res = subprocess.run(["typst", "--version"], capture_output=True, text=True)
    ver = res.stdout.strip() if res.returncode == 0 else "unbekannt"
    print(f"[OK]     {ver} ({typst_path})")
  else:
    print("[FEHLER] 'typst' nicht im PATH gefunden (z. B. brew install typst / winget install Typst.Typst)")
    all_ok = False

  # 4. Eingebettete Paket-Assets prüfen
  typ_files = list(TYPST_LIB_DIR.glob("*.typ")) if TYPST_LIB_DIR.is_dir() else []
  if typ_files and DEFAULT_CSS_PATH.is_file():
    print(f"[OK]     Paket-Assets ({len(typ_files)} Typst-Libs + {DEFAULT_CSS_PATH.name})")
  else:
    print(f"[FEHLER] Paket-Assets unvollständig unter {TYPST_LIB_DIR.parent}")
    all_ok = False

  # 5. Optionale Server-Pakete prüfen
  try:
    import fastapi
    import uvicorn
    print(f"[OK]     Server-Extra (FastAPI {fastapi.__version__}, Uvicorn)")
  except ImportError:
    print("[INFO]   Server-Extra nicht installiert (optional: pip install \".[server]\")")

  print("-" * 55)
  if all_ok:
    print("Status: Bereit für bookflow-xlate und bookflow-publish.")
    sys.exit(0)
  else:
    print("Status: Bitte fehlende Voraussetzungen beheben.")
    sys.exit(1)

if __name__ == "__main__":
  main()
