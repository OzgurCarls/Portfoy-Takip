import sys
from pathlib import Path

# PyInstaller --onefile paketinde kaynak dosyalar (icon vb.) çalışma anında
# geçici bir klasöre (_MEIPASS) çıkarılır; veritabanının aksine bunlar salt
# okunur olduğu için bu geçicilik sorun değil (bkz. db.py'deki BASE_DIR notu).
if getattr(sys, "frozen", False):
    _BASE_DIR = Path(sys._MEIPASS)
else:
    _BASE_DIR = Path(__file__).resolve().parent.parent

ICON_PATH = _BASE_DIR / "portfolio_app" / "assets" / "icon.ico"
