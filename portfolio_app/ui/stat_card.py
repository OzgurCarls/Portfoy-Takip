from PySide6.QtWidgets import QFrame, QVBoxLayout, QLabel

from . import theme


class StatCard(QFrame):
    """Dashboard üstündeki KPI kutucuğu (ör. Toplam Değer, Kâr/Zarar)."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        title_label = QLabel(title.upper())
        title_label.setObjectName("statCardTitle")
        self.value_label = QLabel("—")
        self.value_label.setObjectName("statCardValue")

        layout.addWidget(title_label)
        layout.addWidget(self.value_label)

    def set_value(self, text: str, color: str = theme.TEXT_PRIMARY):
        self.value_label.setText(text)
        self.value_label.setStyleSheet(f"color: {color}; font-size: 22px; font-weight: 600;")
