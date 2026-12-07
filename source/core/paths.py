from pathlib import Path

# Always points to the installed 'source/assets' folder
PACKAGE_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PACKAGE_ROOT / "assets"
TYPST_LIB_DIR = ASSETS_DIR / "typst"
DEFAULT_CSS_PATH = ASSETS_DIR / "styles.css"
