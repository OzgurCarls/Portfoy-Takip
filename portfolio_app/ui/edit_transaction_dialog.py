from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QDateEdit, QDialogButtonBox,
    QMessageBox, QLabel,
)


class EditTransactionDialog(QDialog):
    """Mevcut bir işlemin adet/fiyat/tarih/not/tip alanlarını düzenler. Varlık
    (sembol/tür) değiştirilemez — bu, işlemi farklı bir varlığa taşımak anlamına
    gelir ki bu ayrı bir işlem (silip yeniden ekleme)."""

    def __init__(self, asset: dict, transaction: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"İşlemi Düzenle — {asset['symbol']}")
        self.setMinimumWidth(360)

        self.tx_type_combo = QComboBox()
        self.tx_type_combo.addItem("Alış", "buy")
        self.tx_type_combo.addItem("Satış", "sell")
        self.tx_type_combo.setCurrentIndex(0 if transaction["tx_type"] == "buy" else 1)

        self.quantity_edit = QLineEdit(f"{transaction['quantity']:g}")
        self.price_edit = QLineEdit(f"{transaction['price']:.2f}")

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.fromString(transaction["tx_date"], "yyyy-MM-dd"))

        self.note_edit = QLineEdit(transaction["note"] or "")

        layout = QFormLayout(self)
        layout.addRow("Varlık:", QLabel(f"{asset['symbol']} ({asset['name'] or '-'})"))
        layout.addRow("İşlem Tipi:", self.tx_type_combo)
        layout.addRow("Adet:", self.quantity_edit)
        layout.addRow("Birim Fiyat:", self.price_edit)
        layout.addRow("Tarih:", self.date_edit)
        layout.addRow("Not:", self.note_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _on_accept(self):
        try:
            float(self.quantity_edit.text().replace(",", "."))
            float(self.price_edit.text().replace(",", "."))
        except ValueError:
            QMessageBox.warning(self, "Geçersiz değer", "Adet ve fiyat sayısal olmalı.")
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "tx_type": self.tx_type_combo.currentData(),
            "quantity": float(self.quantity_edit.text().replace(",", ".")),
            "price": float(self.price_edit.text().replace(",", ".")),
            "tx_date": self.date_edit.date().toString("yyyy-MM-dd"),
            "note": self.note_edit.text().strip(),
        }
