"""Koyu finansal dashboard teması.

Renkler dataviz becerisinin doğrulanmış koyu palet referansından (references/palette.md)
alınmıştır: sabit sıralı kategorik renkler, durum renkleri (good/critical) ve
yüzey/metin tonları. Kategorik sıra hiçbir yerde döngüye sokulmaz (ilk seri her
zaman aynı rengi alır).
"""

PAGE_BG = "#0d0d0d"
SURFACE = "#1a1a19"
SURFACE_ALT = "#222220"
BORDER = "rgba(255,255,255,0.10)"
GRIDLINE = "#2c2c2a"
BASELINE = "#383835"

TEXT_PRIMARY = "#ffffff"
TEXT_SECONDARY = "#c3c2b7"
TEXT_MUTED = "#898781"

ACCENT = "#3987e5"
ACCENT_HOVER = "#5599ec"
GOOD = "#0ca30c"
CRITICAL = "#e66767"

# Sabit sıralı kategorik palet (dataviz color-formula.md): pasta grafik dilimleri
# ve gerekirse başka çoklu-seri gösterimler bu sırayla, döngüye sokulmadan kullanılır.
CATEGORICAL = [
    "#3987e5",  # blue
    "#d95926",  # orange
    "#199e70",  # aqua
    "#c98500",  # yellow
    "#d55181",  # magenta
    "#008300",  # green
    "#9085e9",  # violet
    "#e66767",  # red
]

STYLESHEET = f"""
QWidget {{
    background-color: {PAGE_BG};
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}}

QMainWindow {{
    background-color: {PAGE_BG};
}}

QLabel {{
    color: {TEXT_SECONDARY};
    background: transparent;
}}

QLabel#appTitle {{
    color: {TEXT_PRIMARY};
    font-size: 18px;
    font-weight: 600;
}}

QFrame#statCard {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}

QLabel#statCardTitle {{
    color: {TEXT_MUTED};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}}

QLabel#statCardValue {{
    color: {TEXT_PRIMARY};
    font-size: 22px;
    font-weight: 600;
}}

QPushButton {{
    background-color: {SURFACE_ALT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 14px;
}}

QPushButton:hover {{
    background-color: #2a2a28;
    border-color: {ACCENT};
}}

QPushButton:pressed {{
    background-color: #1f1f1d;
}}

QPushButton#primaryButton {{
    background-color: {ACCENT};
    border: 1px solid {ACCENT};
    color: #ffffff;
    font-weight: 600;
}}

QPushButton#primaryButton:hover {{
    background-color: {ACCENT_HOVER};
}}

QComboBox, QLineEdit, QDateEdit {{
    background-color: {SURFACE_ALT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px 8px;
}}

QComboBox:hover, QLineEdit:hover, QDateEdit:hover {{
    border-color: {ACCENT};
}}

QComboBox QAbstractItemView {{
    background-color: {SURFACE_ALT};
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT};
    outline: none;
}}

QTableWidget {{
    background-color: {SURFACE};
    alternate-background-color: {SURFACE_ALT};
    gridline-color: {GRIDLINE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
}}

QTableWidget::item {{
    padding: 6px 10px;
    border: none;
}}

QHeaderView::section {{
    background-color: {SURFACE_ALT};
    color: {TEXT_MUTED};
    padding: 6px;
    border: none;
    border-bottom: 1px solid {BORDER};
    font-weight: 600;
}}

QTableWidget QTableCornerButton::section {{
    background-color: {SURFACE_ALT};
    border: none;
}}

QSplitter::handle {{
    background-color: {PAGE_BG};
    width: 6px;
}}

QDialog {{
    background-color: {PAGE_BG};
}}

QMessageBox {{
    background-color: {SURFACE};
}}

QScrollBar:vertical {{
    background: {PAGE_BG};
    width: 10px;
    margin: 0;
}}

QScrollBar::handle:vertical {{
    background: {SURFACE_ALT};
    border-radius: 5px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: {ACCENT};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""
