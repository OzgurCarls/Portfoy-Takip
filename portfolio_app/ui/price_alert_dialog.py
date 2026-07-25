from PySide6.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QDialogButtonBox, QMessageBox,
)


class PriceAlertDialog(QDialog):
    def __init__(self, holdings: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fiyat Alarmı Ekle")
        self.setMinimumWidth(320)

        self.asset_combo = QComboBox()
        for item in holdings:
            asset = item["asset"]
            label = f"{asset['symbol']} ({asset['name']})" if asset["name"] else asset["symbol"]
            self.asset_combo.addItem(label, asset["id"])

        self.direction_combo = QComboBox()
        self.direction_combo.addItem("Üzerine çıkınca", "above")
        self.direction_combo.addItem("Altına inince", "below")

        self.price_edit = QLineEdit()

        layout = QFormLayout(self)
        layout.addRow("Varlık:", self.asset_combo)
        layout.addRow("Koşul:", self.direction_combo)
        layout.addRow("Hedef Fiyat:", self.price_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _on_accept(self):
        if self.asset_combo.count() == 0:
            QMessageBox.warning(
                self, "Varlık yok", "Alarm eklemek için önce portföyünüzde bir varlık olmalı."
            )
            return
        try:
            float(self.price_edit.text().replace(",", "."))
        except ValueError:
            QMessageBox.warning(self, "Geçersiz değer", "Hedef fiyat sayısal olmalı.")
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "asset_id": self.asset_combo.currentData(),
            "direction": self.direction_combo.currentData(),
            "target_price": float(self.price_edit.text().replace(",", ".")),
        }
