import csv
import ctypes
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

from PySide6.QtCore import QThread, Signal, QTimer, Qt, QSize
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QPushButton, QLabel, QHeaderView, QComboBox, QSplitter,
    QLineEdit, QFileDialog, QMessageBox, QSystemTrayIcon, QStyle, QInputDialog, QFrame,
    QStackedWidget, QMenu,
)

from .. import db, portfolio as portfolio_calc, price_providers
from ..resources import ICON_PATH
from .add_transaction_dialog import AddTransactionDialog
from .transaction_history_dialog import TransactionHistoryDialog
from .charts_panel import ChartsPanel
from .price_alert_dialog import PriceAlertDialog
from .alerts_dialog import AlertsDialog
from .stat_card import StatCard
from . import theme

REFRESH_INTERVAL_MS = 30_000

ASSET_TYPE_LABELS = {
    "stock": "Hisse",
    "crypto": "Kripto",
    "currency": "Döviz",
    "fund": "Fon",
    "gold": "Altın",
    "silver": "Gümüş",
}

COLUMNS = [
    "Sembol", "Ad", "Tür", "Adet", "Ort. Maliyet",
    "Güncel Fiyat", "Güncel Değer", "Kâr/Zarar", "Kâr/Zarar %",
]
NUMERIC_COLUMNS = {3, 4, 5, 6, 7, 8}
PNL_COLUMNS = {7, 8}

# Bu sütunların başlığı, görüntüleme para birimine (TL/USD) göre parantez
# içinde sembol alır (ör. "Ort. Maliyet (₺)" / "Ort. Maliyet ($)").
CURRENCY_COLUMNS = {4: "Ort. Maliyet", 5: "Güncel Fiyat", 6: "Güncel Değer", 7: "Kâr/Zarar"}
CURRENCY_SYMBOLS = {"TRY": "₺", "USD": "$"}


def _convert_currency(amount: float | None, native: str, target: str, usdtry_rate: float | None) -> float | None:
    """amount'u native para biriminden target'a çevirir. native == target ise
    olduğu gibi döner; farklıysa güncel USD/TRY kuru gerekir (yoksa None döner)."""
    if amount is None:
        return None
    if native == target:
        return amount
    if usdtry_rate is None:
        return None
    if native == "TRY" and target == "USD":
        return amount / usdtry_rate
    if native == "USD" and target == "TRY":
        return amount * usdtry_rate
    return None

# Her varlık türü, pasta grafikteki sabit sıralı kategorik paletten kendi rengini alır;
# böylece tablodaki "Tür" etiketi ile dağılım grafiğindeki dilim rengi tutarlı kalır.
ASSET_TYPE_COLORS = {
    asset_type: theme.CATEGORICAL[index % len(theme.CATEGORICAL)]
    for index, asset_type in enumerate(ASSET_TYPE_LABELS)
}


def _make_separator() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.VLine)
    line.setFixedWidth(1)
    line.setStyleSheet(f"background-color: {theme.BORDER}; border: none;")
    return line


class NumericTableWidgetItem(QTableWidgetItem):
    """Metin yerine sayısal değere göre sıralanan tablo hücresi."""

    def __init__(self, value: float | None, text: str):
        super().__init__(text)
        self.numeric_value = value if value is not None else float("-inf")

    def __lt__(self, other):
        if isinstance(other, NumericTableWidgetItem):
            return self.numeric_value < other.numeric_value
        return super().__lt__(other)


class PriceFetchWorker(QThread):
    # Signal(object), Signal(dict) değil: dict'in anahtarları int (asset_id) olduğu
    # için Qt'nin QVariantMap dönüşümü (yalnızca str key destekler) veriyi sessizce
    # boşaltıyordu — object olarak taşımak Python dict'i olduğu gibi geçirir.
    # İkinci object parametresi: o anki USD/TRY kuru (TL/USD görüntüleme çevrimi için).
    finished_with_prices = Signal(object, object)

    def __init__(self, holdings: list[dict]):
        super().__init__()
        self.holdings = holdings

    def run(self):
        results = {}

        def fetch_one(item):
            asset = item["asset"]
            price = price_providers.fetch_price(asset["symbol"], asset["asset_type"])
            return asset["id"], price

        with ThreadPoolExecutor(max_workers=8) as executor:
            for asset_id, price in executor.map(fetch_one, self.holdings):
                results[asset_id] = price

        usdtry_rate = price_providers.get_usd_try_rate()
        self.finished_with_prices.emit(results, usdtry_rate)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Portföy Takip")
        self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(1450, 900)

        self.holdings: list[dict] = []
        self.worker: PriceFetchWorker | None = None
        self.current_portfolio_id: int = db.get_portfolios()[0]["id"]
        self.display_currency: str = "TRY"
        self.last_prices: dict = {}
        self.last_usdtry_rate: float | None = None

        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(20, 16, 20, 16)
        outer_layout.setSpacing(14)

        title_label = QLabel("Portföy Takip")
        title_label.setObjectName("appTitle")
        outer_layout.addWidget(title_label)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_total_value = StatCard("Toplam Değer")
        self.kpi_total_pnl = StatCard("Toplam Kâr/Zarar")
        self.kpi_total_pnl_pct = StatCard("Getiri %")
        self.kpi_asset_count = StatCard("Varlık Sayısı")
        for card in (self.kpi_total_value, self.kpi_total_pnl, self.kpi_total_pnl_pct, self.kpi_asset_count):
            kpi_row.addWidget(card)
        outer_layout.addLayout(kpi_row)

        style = self.style()

        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        self.portfolio_combo = QComboBox()
        self.portfolio_combo.currentIndexChanged.connect(self.on_portfolio_changed)
        self.new_portfolio_button = QPushButton(" Yeni Portföy")
        self.new_portfolio_button.setIcon(style.standardIcon(QStyle.SP_FileDialogNewFolder))
        self.new_portfolio_button.clicked.connect(self.on_new_portfolio)
        self.delete_portfolio_button = QPushButton(" Portföyü Sil")
        self.delete_portfolio_button.setIcon(style.standardIcon(QStyle.SP_TrashIcon))
        self.delete_portfolio_button.clicked.connect(self.on_delete_portfolio)
        self.rename_portfolio_button = QPushButton("Adını Değiştir")
        self.rename_portfolio_button.clicked.connect(self.on_rename_portfolio)
        self.add_button = QPushButton("+ İşlem Ekle")
        self.add_button.setObjectName("primaryButton")
        self.add_button.clicked.connect(self.on_add_transaction)
        self.refresh_button = QPushButton(" Şimdi Yenile")
        self.refresh_button.setIcon(style.standardIcon(QStyle.SP_BrowserReload))
        self.refresh_button.clicked.connect(self.refresh_prices)
        self.type_filter_combo = QComboBox()
        self.type_filter_combo.addItem("Tümü", None)
        for asset_type, label in ASSET_TYPE_LABELS.items():
            self.type_filter_combo.addItem(label, asset_type)
        self.type_filter_combo.currentIndexChanged.connect(self.apply_filter)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Ara (sembol/ad)...")
        self.search_edit.setMaximumWidth(180)
        self.search_edit.textChanged.connect(self.apply_filter)
        self.export_button = QPushButton(" CSV Dışa Aktar")
        self.export_button.setIcon(style.standardIcon(QStyle.SP_DialogSaveButton))
        self.export_button.clicked.connect(self.on_export_csv)
        self.add_alert_button = QPushButton("+ Alarm Ekle")
        self.add_alert_button.clicked.connect(self.on_add_alert)
        self.view_alerts_button = QPushButton(" Alarmlar")
        self.view_alerts_button.setIcon(style.standardIcon(QStyle.SP_FileDialogListView))
        self.view_alerts_button.clicked.connect(self.on_view_alerts)
        self.currency_toggle_button = QPushButton(self._currency_button_label())
        self.currency_toggle_button.setToolTip(
            "Değer ve kâr/zararı TL ile USD arasında görüntülemek için tıklayın."
        )
        self.currency_toggle_button.clicked.connect(self.on_toggle_currency)
        self.status_label = QLabel("Henüz güncellenmedi")

        icon_size = QSize(15, 15)
        for button in (
            self.new_portfolio_button, self.delete_portfolio_button,
            self.refresh_button, self.export_button, self.view_alerts_button,
        ):
            button.setIconSize(icon_size)

        button_row.addWidget(QLabel("Portföy:"))
        button_row.addWidget(self.portfolio_combo)
        button_row.addWidget(self.new_portfolio_button)
        button_row.addWidget(self.rename_portfolio_button)
        button_row.addWidget(self.delete_portfolio_button)
        button_row.addWidget(_make_separator())
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.refresh_button)
        button_row.addWidget(self.export_button)
        button_row.addWidget(_make_separator())
        button_row.addWidget(self.add_alert_button)
        button_row.addWidget(self.view_alerts_button)
        button_row.addWidget(_make_separator())
        button_row.addWidget(self.currency_toggle_button)
        button_row.addWidget(_make_separator())
        button_row.addWidget(QLabel("Tür Filtresi:"))
        button_row.addWidget(self.type_filter_combo)
        button_row.addWidget(self.search_edit)
        button_row.addStretch()
        button_row.addWidget(self.status_label)
        outer_layout.addLayout(button_row)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.cellDoubleClicked.connect(self.on_row_double_clicked)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.on_table_context_menu)
        for col in NUMERIC_COLUMNS:
            self.table.horizontalHeaderItem(col).setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.empty_state = self._build_empty_state()

        self.table_stack = QStackedWidget()
        self.table_stack.addWidget(self.table)
        self.table_stack.addWidget(self.empty_state)

        self.charts_panel = ChartsPanel()
        self.charts_panel.setMinimumWidth(360)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.table_stack)
        splitter.addWidget(self.charts_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        outer_layout.addWidget(splitter, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_prices)
        self.timer.start(REFRESH_INTERVAL_MS)

        self.tray_icon = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon = QSystemTrayIcon(self)
            self.tray_icon.setIcon(self.style().standardIcon(QStyle.SP_MessageBoxInformation))
            self.tray_icon.show()

        self.reload_portfolio_combo()
        self.load_portfolio()
        self.charts_panel.update_history(db.get_portfolio_snapshots(self.current_portfolio_id))
        self.refresh_prices()
        self._apply_dark_title_bar()

    def _build_empty_state(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(10)

        icon_label = QLabel()
        icon_pixmap = QPixmap(str(ICON_PATH)).scaled(
            64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        icon_label.setPixmap(icon_pixmap)
        icon_label.setAlignment(Qt.AlignCenter)

        title_label = QLabel("Henüz işlem eklenmedi")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-size: 15px; font-weight: 600;")

        hint_label = QLabel("Portföyünüzü oluşturmak için aşağıdaki butonla ilk işleminizi ekleyin.")
        hint_label.setAlignment(Qt.AlignCenter)
        hint_label.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 12px;")

        cta_button = QPushButton("+ İşlem Ekle")
        cta_button.setObjectName("primaryButton")
        cta_button.clicked.connect(self.on_add_transaction)

        layout.addWidget(icon_label)
        layout.addWidget(title_label)
        layout.addWidget(hint_label)
        layout.addSpacing(6)
        layout.addWidget(cta_button, alignment=Qt.AlignCenter)
        return widget

    def _apply_dark_title_bar(self):
        """Pencere başlık çubuğunu Windows'ta koyu temaya uydurur (DWM immersive dark mode)."""
        if sys.platform != "win32":
            return
        try:
            hwnd = int(self.winId())
            value = ctypes.c_int(1)
            dwmapi = ctypes.windll.dwmapi
            for attribute in (20, 19):  # Win10 2004+ / eski derlemeler
                if dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                    break
        except Exception:
            pass

    def reload_portfolio_combo(self):
        self.portfolio_combo.blockSignals(True)
        self.portfolio_combo.clear()
        for portfolio in db.get_portfolios():
            self.portfolio_combo.addItem(portfolio["name"], portfolio["id"])
        index = self.portfolio_combo.findData(self.current_portfolio_id)
        self.portfolio_combo.setCurrentIndex(max(index, 0))
        self.portfolio_combo.blockSignals(False)

    def on_portfolio_changed(self):
        portfolio_id = self.portfolio_combo.currentData()
        if portfolio_id is None or portfolio_id == self.current_portfolio_id:
            return
        self.current_portfolio_id = portfolio_id
        self.load_portfolio()
        self.charts_panel.update_history(db.get_portfolio_snapshots(self.current_portfolio_id))
        self.refresh_prices()

    def on_new_portfolio(self):
        name, ok = QInputDialog.getText(self, "Yeni Portföy", "Portföy adı:")
        name = name.strip()
        if not ok or not name:
            return
        try:
            new_id = db.create_portfolio(name)
        except Exception:
            QMessageBox.warning(self, "Hata", "Bu isimde bir portföy zaten var.")
            return
        self.current_portfolio_id = new_id
        self.reload_portfolio_combo()
        self.load_portfolio()
        self.charts_panel.update_history(db.get_portfolio_snapshots(self.current_portfolio_id))
        self.refresh_prices()

    def on_rename_portfolio(self):
        portfolios = db.get_portfolios()
        current = next((p for p in portfolios if p["id"] == self.current_portfolio_id), None)
        if current is None:
            return
        name, ok = QInputDialog.getText(
            self, "Portföyü Yeniden Adlandır", "Yeni ad:", text=current["name"]
        )
        name = name.strip()
        if not ok or not name or name == current["name"]:
            return
        try:
            db.rename_portfolio(self.current_portfolio_id, name)
        except Exception:
            QMessageBox.warning(self, "Hata", "Bu isimde bir portföy zaten var.")
            return
        self.reload_portfolio_combo()

    def on_delete_portfolio(self):
        portfolios = db.get_portfolios()
        if len(portfolios) <= 1:
            QMessageBox.warning(self, "Silinemez", "Son kalan portföy silinemez.")
            return
        current = next((p for p in portfolios if p["id"] == self.current_portfolio_id), None)
        name = current["name"] if current else ""
        confirm = QMessageBox.question(
            self, "Portföyü Sil",
            f"\"{name}\" portföyünü silmek istediğinize emin misiniz?\n"
            "Bu portföydeki tüm işlemler, alarmlar ve geçmiş değer kayıtları "
            "kalıcı olarak silinecek. Bu işlem geri alınamaz.",
        )
        if confirm != QMessageBox.Yes:
            return
        db.delete_portfolio(self.current_portfolio_id)
        remaining = db.get_portfolios()
        self.current_portfolio_id = remaining[0]["id"]
        self.reload_portfolio_combo()
        self.load_portfolio()
        self.charts_panel.update_history(db.get_portfolio_snapshots(self.current_portfolio_id))
        self.refresh_prices()

    def load_portfolio(self):
        self.holdings = portfolio_calc.get_portfolio(self.current_portfolio_id)
        self.render_table()
        self.kpi_asset_count.set_value(str(len(self.holdings)))

    def _currency_button_label(self) -> str:
        return "₺ TL" if self.display_currency == "TRY" else "$ USD"

    def on_toggle_currency(self):
        self.display_currency = "USD" if self.display_currency == "TRY" else "TRY"
        self.currency_toggle_button.setText(self._currency_button_label())
        self.render_table(self.last_prices)
        self.update_kpis(self.last_prices)

    def _prices_in_try(self, prices: dict) -> dict:
        """Ham (native para birimindeki) fiyatları TL'ye çevirir — pasta grafiği
        ve gün sonu snapshot'ı her zaman TL bazlı tutulur (görüntüleme geçişinden
        bağımsız), aksi halde farklı para birimindeki varlıklar orantısız
        büyür/küçülür."""
        result = {}
        for item in self.holdings:
            asset = item["asset"]
            price = prices.get(asset["id"])
            if price is None:
                continue
            native = price_providers.asset_native_currency(asset["symbol"], asset["asset_type"])
            converted = _convert_currency(price, native, "TRY", self.last_usdtry_rate)
            if converted is not None:
                result[asset["id"]] = converted
        return result

    def update_kpis(self, prices: dict):
        target = self.display_currency
        total_value = 0.0
        total_cost = 0.0
        for item in self.holdings:
            asset = item["asset"]
            price = prices.get(asset["id"])
            if price is None:
                continue
            native = price_providers.asset_native_currency(asset["symbol"], asset["asset_type"])
            price_disp = _convert_currency(price, native, target, self.last_usdtry_rate)
            cost_disp = _convert_currency(item["avg_cost"], native, target, self.last_usdtry_rate)
            if price_disp is None or cost_disp is None:
                continue
            total_value += item["quantity"] * price_disp
            total_cost += item["quantity"] * cost_disp

        total_pnl = total_value - total_cost
        total_pnl_pct = (total_pnl / total_cost * 100) if total_cost else 0.0
        pnl_color = theme.GOOD if total_pnl >= 0 else theme.CRITICAL
        arrow = "▲" if total_pnl >= 0 else "▼"
        symbol = CURRENCY_SYMBOLS[target]

        self.kpi_total_value.set_value(f"{total_value:.2f} {symbol}")
        self.kpi_total_pnl.set_value(f"{arrow} {total_pnl:+.2f} {symbol}", pnl_color)
        self.kpi_total_pnl_pct.set_value(f"{arrow} {total_pnl_pct:+.2f}%", pnl_color)
        self.kpi_asset_count.set_value(str(len(self.holdings)))

    def render_table(self, prices: dict | None = None):
        prices = prices or {}
        target = self.display_currency
        symbol = CURRENCY_SYMBOLS[target]
        for col, base_label in CURRENCY_COLUMNS.items():
            self.table.horizontalHeaderItem(col).setText(f"{base_label} ({symbol})")

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(self.holdings))
        for row, item in enumerate(self.holdings):
            asset = item["asset"]
            quantity = item["quantity"]
            native = price_providers.asset_native_currency(asset["symbol"], asset["asset_type"])
            avg_cost = _convert_currency(item["avg_cost"], native, target, self.last_usdtry_rate)
            price = _convert_currency(prices.get(asset["id"]), native, target, self.last_usdtry_rate)

            current_value = cost_value = pnl = pnl_pct = None
            if price is not None and avg_cost is not None:
                current_value = quantity * price
                cost_value = quantity * avg_cost
                pnl = current_value - cost_value
                pnl_pct = (pnl / cost_value * 100) if cost_value else 0.0

            cells = [
                QTableWidgetItem(asset["symbol"]),
                QTableWidgetItem(asset["name"] or ""),
                QTableWidgetItem(ASSET_TYPE_LABELS.get(asset["asset_type"], asset["asset_type"])),
                NumericTableWidgetItem(quantity, f"{quantity:g}"),
                NumericTableWidgetItem(avg_cost, f"{avg_cost:.2f}" if avg_cost is not None else "—"),
                NumericTableWidgetItem(price, f"{price:.2f}" if price is not None else "—"),
                NumericTableWidgetItem(current_value, f"{current_value:.2f}" if current_value is not None else "—"),
                NumericTableWidgetItem(pnl, f"{pnl:.2f}" if pnl is not None else "—"),
                NumericTableWidgetItem(pnl_pct, f"{pnl_pct:.2f}%" if pnl_pct is not None else "—"),
            ]
            cells[0].setData(Qt.UserRole, asset)
            pnl_color = QColor(theme.GOOD if pnl >= 0 else theme.CRITICAL) if pnl is not None else None
            pnl_pct_color = QColor(theme.GOOD if pnl_pct >= 0 else theme.CRITICAL) if pnl_pct is not None else None
            type_color = QColor(ASSET_TYPE_COLORS.get(asset["asset_type"], theme.TEXT_SECONDARY))
            for col, cell in enumerate(cells):
                if col in NUMERIC_COLUMNS:
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if col == 2:
                    cell.setForeground(type_color)
                elif col == 7 and pnl_color is not None:
                    cell.setForeground(pnl_color)
                elif col == 8 and pnl_pct_color is not None:
                    cell.setForeground(pnl_pct_color)
                self.table.setItem(row, col, cell)

        self.table.setSortingEnabled(True)
        self.apply_filter()
        self.table_stack.setCurrentWidget(self.table if self.holdings else self.empty_state)

    def refresh_prices(self):
        if self.worker is not None and self.worker.isRunning():
            return
        self.status_label.setText("Güncelleniyor...")
        self.worker = PriceFetchWorker(self.holdings)
        self.worker.finished_with_prices.connect(self.on_prices_ready)
        self.worker.start()

    def on_prices_ready(self, prices: dict, usdtry_rate: float | None):
        self.last_prices = prices
        self.last_usdtry_rate = usdtry_rate
        self.render_table(prices)
        prices_try = self._prices_in_try(prices)
        self.charts_panel.update_distribution(self.holdings, prices_try)
        self.update_kpis(prices)
        self.check_alerts(prices)

        total_value = sum(
            item["quantity"] * prices_try[item["asset"]["id"]]
            for item in self.holdings
            if prices_try.get(item["asset"]["id"]) is not None
        )
        if total_value > 0:
            db.save_portfolio_snapshot(self.current_portfolio_id, date.today().isoformat(), total_value)
            self.charts_panel.update_history(db.get_portfolio_snapshots(self.current_portfolio_id))

        now = datetime.now().strftime("%H:%M:%S")
        self.status_label.setText(f"Son güncelleme: {now}")

    def apply_filter(self):
        selected_type = self.type_filter_combo.currentData()
        search_text = self.search_edit.text().strip().lower()
        for row in range(self.table.rowCount()):
            asset = self.table.item(row, 0).data(Qt.UserRole)
            type_mismatch = selected_type is not None and asset["asset_type"] != selected_type
            text_mismatch = bool(search_text) and (
                search_text not in asset["symbol"].lower()
                and search_text not in (asset["name"] or "").lower()
            )
            self.table.setRowHidden(row, type_mismatch or text_mismatch)

    def check_alerts(self, prices: dict):
        # Hedef fiyat, varlığın doğal para biriminde (ör. USDT paritesi için USD)
        # karşılaştırılır — TL/USD görüntüleme geçişinden etkilenmez.
        for alert in db.get_active_alerts():
            price = prices.get(alert["asset_id"])
            if price is None:
                continue
            hit = (
                (alert["direction"] == "above" and price >= alert["target_price"])
                or (alert["direction"] == "below" and price <= alert["target_price"])
            )
            if not hit:
                continue
            db.mark_alert_triggered(alert["id"])
            message = f"{alert['symbol']} fiyatı {price:.2f} oldu (hedef: {alert['target_price']:.2f})"
            if self.tray_icon is not None:
                self.tray_icon.showMessage(
                    "Fiyat Alarmı", message, QSystemTrayIcon.Information, 10_000
                )
            else:
                # Sistem tepsisi yoksa arka plandaki otomatik yenilemeyi bloke eden
                # modal bir diyalog yerine durum satırında (bloke etmeyen) göster.
                self.status_label.setText(f"⚠ {message}")

    def on_add_alert(self):
        dialog = PriceAlertDialog(self.holdings, self)
        if dialog.exec():
            data = dialog.get_data()
            db.add_price_alert(data["asset_id"], data["direction"], data["target_price"])

    def on_view_alerts(self):
        AlertsDialog(self).exec()

    def on_export_csv(self):
        default_name = f"portfoy_{date.today().isoformat()}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "CSV Olarak Dışa Aktar", default_name, "CSV Dosyası (*.csv)"
        )
        if not path:
            return

        # utf-8-sig: Excel'in Türkçe karakterleri BOM olmadan bozarak göstermesini önler.
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            # Statik COLUMNS değil, tablonun o anki başlıkları yazılıyor — para
            # birimi sütunları (Ort. Maliyet/Güncel Fiyat/Değer/Kâr-Zarar) TL/USD
            # geçişine göre parantez içindeki sembolü değiştiriyor (bkz. CURRENCY_COLUMNS).
            writer.writerow(
                self.table.horizontalHeaderItem(col).text() for col in range(self.table.columnCount())
            )
            for row in range(self.table.rowCount()):
                if self.table.isRowHidden(row):
                    continue
                writer.writerow(
                    self.table.item(row, col).text() for col in range(self.table.columnCount())
                )

        QMessageBox.information(self, "Dışa Aktarıldı", f"Portföy CSV olarak kaydedildi:\n{path}")

    def on_row_double_clicked(self, row: int, _column: int):
        asset = self.table.item(row, 0).data(Qt.UserRole)
        dialog = TransactionHistoryDialog(asset, self)
        dialog.exec()
        self.load_portfolio()
        self.refresh_prices()

    def on_table_context_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        asset = self.table.item(row, 0).data(Qt.UserRole)

        menu = QMenu(self)
        history_action = menu.addAction("İşlem Geçmişi / Sil...")
        delete_asset_action = menu.addAction(f"\"{asset['symbol']}\" Varlığını Sil (tüm işlemleriyle)")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))

        if chosen == history_action:
            dialog = TransactionHistoryDialog(asset, self)
            dialog.exec()
            self.load_portfolio()
            self.refresh_prices()
        elif chosen == delete_asset_action:
            confirm = QMessageBox.question(
                self, "Varlığı Sil",
                f"\"{asset['symbol']}\" varlığını ve ona ait tüm işlemleri/alarmları "
                "silmek istediğinize emin misiniz? Bu işlem geri alınamaz.",
            )
            if confirm != QMessageBox.Yes:
                return
            db.delete_asset(asset["id"])
            self.load_portfolio()
            self.refresh_prices()

    def on_add_transaction(self):
        dialog = AddTransactionDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            asset_id = db.get_or_create_asset(
                self.current_portfolio_id, data["symbol"], data["asset_type"], data["name"]
            )
            db.add_transaction(
                asset_id, data["tx_type"], data["quantity"],
                data["price"], data["tx_date"], data["note"],
            )
            self.load_portfolio()
            self.refresh_prices()
