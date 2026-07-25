from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QMessageBox, QLabel,
)

from .. import db
from .edit_transaction_dialog import EditTransactionDialog

TX_TYPE_LABELS = {"buy": "Alış", "sell": "Satış"}

COLUMNS = ["Tarih", "Tip", "Adet", "Birim Fiyat", "Not"]


class TransactionHistoryDialog(QDialog):
    def __init__(self, asset: dict, parent=None):
        super().__init__(parent)
        self.asset = asset
        self.setWindowTitle(f"İşlemler — {asset['symbol']}")
        self.setMinimumSize(500, 350)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{asset['symbol']} ({asset['name'] or '-'})"))

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.cellDoubleClicked.connect(self.on_row_double_clicked)
        layout.addWidget(self.table)

        button_row = QHBoxLayout()
        self.edit_button = QPushButton("Düzenle")
        self.edit_button.clicked.connect(self.on_edit)
        button_row.addWidget(self.edit_button)
        self.delete_button = QPushButton("Seçili İşlemi Sil")
        self.delete_button.clicked.connect(self.on_delete)
        button_row.addWidget(self.delete_button)
        button_row.addStretch()
        close_button = QPushButton("Kapat")
        close_button.clicked.connect(self.accept)
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

        self.load_transactions()

    def load_transactions(self):
        self.transactions = db.get_transactions(self.asset["id"])
        self.table.setRowCount(len(self.transactions))
        for row, tx in enumerate(self.transactions):
            values = [
                tx["tx_date"],
                TX_TYPE_LABELS.get(tx["tx_type"], tx["tx_type"]),
                f"{tx['quantity']:g}",
                f"{tx['price']:.2f}",
                tx["note"] or "",
            ]
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(str(value)))

    def on_delete(self):
        selected_rows = sorted({idx.row() for idx in self.table.selectedIndexes()})
        if not selected_rows:
            QMessageBox.information(self, "Seçim yok", "Silmek için bir işlem seçin.")
            return
        confirm = QMessageBox.question(
            self, "Onay", f"{len(selected_rows)} işlemi silmek istediğinize emin misiniz?"
        )
        if confirm != QMessageBox.Yes:
            return
        for row in selected_rows:
            db.delete_transaction(self.transactions[row]["id"])
        self.load_transactions()

    def on_edit(self):
        selected_rows = sorted({idx.row() for idx in self.table.selectedIndexes()})
        if len(selected_rows) != 1:
            QMessageBox.information(self, "Seçim", "Düzenlemek için tek bir işlem seçin.")
            return
        self._edit_row(selected_rows[0])

    def on_row_double_clicked(self, row: int, _column: int):
        self._edit_row(row)

    def _edit_row(self, row: int):
        tx = self.transactions[row]
        dialog = EditTransactionDialog(self.asset, tx, self)
        if dialog.exec():
            data = dialog.get_data()
            db.update_transaction(
                tx["id"], data["tx_type"], data["quantity"],
                data["price"], data["tx_date"], data["note"],
            )
            self.load_transactions()
