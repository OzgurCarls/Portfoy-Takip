from datetime import date

from PySide6.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QDateEdit, QDialogButtonBox,
    QMessageBox,
)
from PySide6.QtCore import QDate

ASSET_TYPES = [
    ("Hisse Senedi (BIST)", "stock"),
    ("Kripto Para", "crypto"),
    ("Döviz", "currency"),
    ("Yatırım Fonu (TEFAS)", "fund"),
    ("Altın (Gram)", "gold"),
    ("Gümüş (Gram)", "silver"),
]

SYMBOL_HINTS = {
    "stock": "örn. TUPRS.IS, THYAO.IS",
    "crypto": "örn. BTCUSDT, ETHUSDT",
    "currency": "örn. USDTRY=X, EURTRY=X",
    "fund": "örn. TTE, AFA (TEFAS fon kodu)",
    "gold": "sabit — gram altın (GA)",
    "silver": "sabit — gram gümüş (GAG)",
}

# Altın/gümüş için tek bir enstrüman var (gram bazlı); sembol kullanıcıdan
# alınmaz, sabit kod kullanılır ki aynı varlık farklı yazımlarla ikiye bölünmesin.
FIXED_SYMBOLS = {"gold": "GA", "silver": "GAG"}


class AddTransactionDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("İşlem Ekle")
        self.setMinimumWidth(360)

        self.type_combo = QComboBox()
        for label, _ in ASSET_TYPES:
            self.type_combo.addItem(label)
        self.type_combo.currentIndexChanged.connect(self._update_symbol_hint)

        self.symbol_edit = QLineEdit()
        self.name_edit = QLineEdit()

        self.tx_type_combo = QComboBox()
        self.tx_type_combo.addItem("Alış", "buy")
        self.tx_type_combo.addItem("Satış", "sell")

        self.quantity_edit = QLineEdit()
        self.price_edit = QLineEdit()

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())

        self.note_edit = QLineEdit()

        layout = QFormLayout(self)
        layout.addRow("Varlık Türü:", self.type_combo)
        layout.addRow("Sembol:", self.symbol_edit)
        self.hint_label_row = layout.rowCount() - 1
        layout.addRow("Ad (opsiyonel):", self.name_edit)
        layout.addRow("İşlem Tipi:", self.tx_type_combo)
        layout.addRow("Adet:", self.quantity_edit)
        layout.addRow("Birim Fiyat:", self.price_edit)
        layout.addRow("Tarih:", self.date_edit)
        layout.addRow("Not:", self.note_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self._update_symbol_hint()

    def _update_symbol_hint(self):
        asset_type = ASSET_TYPES[self.type_combo.currentIndex()][1]
        self.symbol_edit.setPlaceholderText(SYMBOL_HINTS[asset_type])
        fixed_symbol = FIXED_SYMBOLS.get(asset_type)
        if fixed_symbol:
            self.symbol_edit.setText(fixed_symbol)
            self.symbol_edit.setReadOnly(True)
        else:
            self.symbol_edit.setReadOnly(False)
            if self.symbol_edit.text() in FIXED_SYMBOLS.values():
                self.symbol_edit.clear()

    def _on_accept(self):
        if not self.symbol_edit.text().strip():
            QMessageBox.warning(self, "Eksik bilgi", "Sembol boş olamaz.")
            return
        try:
            float(self.quantity_edit.text().replace(",", "."))
            float(self.price_edit.text().replace(",", "."))
        except ValueError:
            QMessageBox.warning(self, "Geçersiz değer", "Adet ve fiyat sayısal olmalı.")
            return
        self.accept()

    def get_data(self) -> dict:
        asset_type = ASSET_TYPES[self.type_combo.currentIndex()][1]
        return {
            "asset_type": asset_type,
            "symbol": self.symbol_edit.text().strip(),
            "name": self.name_edit.text().strip(),
            "tx_type": self.tx_type_combo.currentData(),
            "quantity": float(self.quantity_edit.text().replace(",", ".")),
            "price": float(self.price_edit.text().replace(",", ".")),
            "tx_date": self.date_edit.date().toString("yyyy-MM-dd"),
            "note": self.note_edit.text().strip(),
        }
