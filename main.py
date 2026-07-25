import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from portfolio_app import db
from portfolio_app.resources import ICON_PATH
from portfolio_app.ui.main_window import MainWindow
from portfolio_app.ui.theme import STYLESHEET


def main():
    db.init_db()
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    app.setWindowIcon(QIcon(str(ICON_PATH)))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
