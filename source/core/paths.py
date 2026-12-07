from pathlib import Path

# Zeigt immer auf den installierten 'source/assets'-Ordner
PACKAGE_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PACKAGE_ROOT / "assets"
TYPST_LIB_DIR = ASSETS_DIR / "typst"
DEFAULT_CSS_PATH = ASSETS_DIR / "styles.css"
