from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QMessageBox,
)

from .. import db

DIRECTION_LABELS = {"above": "Üzerine çıkınca", "below": "Altına inince"}
COLUMNS = ["Sembol", "Koşul", "Hedef Fiyat", "Durum"]


class AlertsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fiyat Alarmları")
        self.setMinimumSize(450, 320)

        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

        button_row = QHBoxLayout()
        self.delete_button = QPushButton("Seçili Alarmı Sil")
        self.delete_button.clicked.connect(self.on_delete)
        button_row.addWidget(self.delete_button)
        button_row.addStretch()
        close_button = QPushButton("Kapat")
        close_button.clicked.connect(self.accept)
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

        self.load_alerts()

    def load_alerts(self):
        self.alerts = db.get_alerts()
        self.table.setRowCount(len(self.alerts))
        for row, alert in enumerate(self.alerts):
            values = [
                alert["symbol"],
                DIRECTION_LABELS.get(alert["direction"], alert["direction"]),
                f"{alert['target_price']:.2f}",
                "Tetiklendi" if alert["triggered"] else "Aktif",
            ]
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(str(value)))

    def on_delete(self):
        selected_rows = sorted({idx.row() for idx in self.table.selectedIndexes()})
        if not selected_rows:
            QMessageBox.information(self, "Seçim yok", "Silmek için bir alarm seçin.")
            return
        for row in selected_rows:
            db.delete_alert(self.alerts[row]["id"])
        self.load_alerts()
