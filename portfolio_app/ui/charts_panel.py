from PySide6.QtCharts import (
    QChart, QChartView, QPieSeries, QLineSeries, QAreaSeries, QDateTimeAxis, QValueAxis,
)
from PySide6.QtCore import Qt, QDateTime, QPointF
from PySide6.QtGui import QPainter, QColor, QBrush, QPen, QFont, QLinearGradient, QGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QStackedWidget, QLabel

from . import theme

MIN_HISTORY_POINTS = 2


def _style_chart(chart: QChart):
    chart.setBackgroundBrush(QBrush(QColor(theme.SURFACE)))
    chart.setBackgroundRoundness(10)
    chart.setTitleBrush(QBrush(QColor(theme.TEXT_SECONDARY)))
    title_font = QFont("Segoe UI", 10, QFont.DemiBold)
    chart.setTitleFont(title_font)
    chart.legend().setLabelColor(QColor(theme.TEXT_SECONDARY))


def _style_axis(axis):
    axis.setLabelsColor(QColor(theme.TEXT_MUTED))
    axis.setGridLineColor(QColor(theme.GRIDLINE))
    axis.setLinePen(QPen(QColor(theme.BASELINE)))


class ChartsPanel(QWidget):
    """Portföy dağılım (pasta) ve zaman içindeki değer (çizgi) grafiklerini gösterir."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self.pie_chart = QChart()
        self.pie_chart.setTitle("PORTFÖY DAĞILIMI")
        self.pie_chart.legend().setAlignment(Qt.AlignRight)
        _style_chart(self.pie_chart)
        self.pie_view = QChartView(self.pie_chart)
        self.pie_view.setRenderHint(QPainter.Antialiasing)
        self.pie_view.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self.pie_view)

        self.history_chart = QChart()
        self.history_chart.setTitle("ZAMAN İÇİNDE PORTFÖY DEĞERİ")
        self.history_chart.legend().hide()
        _style_chart(self.history_chart)
        self.history_view = QChartView(self.history_chart)
        self.history_view.setRenderHint(QPainter.Antialiasing)
        self.history_view.setStyleSheet("background: transparent; border: none;")

        self.history_placeholder = QLabel(
            "Trend grafiği için en az 2 günlük geçmiş veri gerekiyor.\n"
            "Uygulama her gün otomatik bir anlık görüntü (snapshot) kaydediyor,\n"
            "birkaç gün sonra burada görünecek."
        )
        self.history_placeholder.setAlignment(Qt.AlignCenter)
        self.history_placeholder.setWordWrap(True)
        self.history_placeholder.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 12px; padding: 24px;")

        self.history_stack = QStackedWidget()
        self.history_stack.addWidget(self.history_view)
        self.history_stack.addWidget(self.history_placeholder)
        layout.addWidget(self.history_stack)

    def update_distribution(self, holdings: list[dict], prices: dict):
        series = QPieSeries()
        series.setHoleSize(0.55)
        for item in holdings:
            asset = item["asset"]
            price = prices.get(asset["id"])
            if price is None:
                continue
            value = item["quantity"] * price
            if value > 0:
                series.append(asset["symbol"], value)

        # Sabit sıralı kategorik palet: dilim rengi seri sırasına göre atanır,
        # filtre/sıralama değişse de aynı varlık hep aynı rengi korur.
        for index, pie_slice in enumerate(series.slices()):
            pie_slice.setLabelVisible(True)
            pie_slice.setColor(QColor(theme.CATEGORICAL[index % len(theme.CATEGORICAL)]))
            pie_slice.setLabelColor(QColor(theme.TEXT_SECONDARY))
            pie_slice.setBorderColor(QColor(theme.SURFACE))
            pie_slice.setBorderWidth(2)

        self.pie_chart.removeAllSeries()
        if series.count() > 0:
            self.pie_chart.addSeries(series)

    def update_history(self, snapshots: list[dict]):
        self.history_chart.removeAllSeries()
        for axis in list(self.history_chart.axes()):
            self.history_chart.removeAxis(axis)

        # Tek nokta (uygulama daha yeni kullanılmaya başlandıysa) çizilecek bir
        # çizgi/alan oluşturamaz — Qt Charts hiçbir şey göstermez ve grafik boş
        # görünür. Bu durumda kafa karıştıran boş grafik yerine açıklayıcı bir
        # mesaj gösteriyoruz.
        if len(snapshots) < MIN_HISTORY_POINTS:
            self.history_stack.setCurrentWidget(self.history_placeholder)
            return
        self.history_stack.setCurrentWidget(self.history_view)

        line = QLineSeries()
        timestamps = []
        values = []
        for snap in snapshots:
            dt = QDateTime.fromString(snap["snapshot_date"], "yyyy-MM-dd")
            ts = dt.toMSecsSinceEpoch()
            timestamps.append(ts)
            values.append(snap["total_value"])
            line.append(ts, snap["total_value"])

        # Dönem başına göre yükselişte yeşil, düşüşte kırmızı — trend rengini
        # ilk ve son kapanış değerinden türetiyoruz (tıpkı borsa uygulamalarındaki gibi).
        trend_color = theme.GOOD if snapshots[-1]["total_value"] >= snapshots[0]["total_value"] else theme.CRITICAL

        area = QAreaSeries(line)
        pen = QPen(QColor(trend_color))
        pen.setWidth(2)
        area.setPen(pen)

        gradient = QLinearGradient(QPointF(0, 0), QPointF(0, 1))
        gradient.setCoordinateMode(QGradient.ObjectBoundingMode)
        top_color = QColor(trend_color)
        top_color.setAlpha(110)
        bottom_color = QColor(trend_color)
        bottom_color.setAlpha(0)
        gradient.setColorAt(0.0, top_color)
        gradient.setColorAt(1.0, bottom_color)
        area.setBrush(QBrush(gradient))

        # QAreaSeries, kendisine verilen alt QLineSeries'i C++ tarafında sahiplenmiyor;
        # Python referansı tutulmazsa GC bu nesneyi erken temizleyip sarkan işaretçi
        # yüzünden çizim sırasında çökmeye (access violation) yol açıyordu.
        self._history_line = line
        self._history_area = area
        self.history_chart.addSeries(area)

        axis_x = QDateTimeAxis()
        axis_x.setFormat("dd.MM")
        self.history_chart.addAxis(axis_x, Qt.AlignBottom)
        area.attachAxis(axis_x)
        _style_axis(axis_x)

        axis_y = QValueAxis()
        self.history_chart.addAxis(axis_y, Qt.AlignLeft)
        area.attachAxis(axis_y)
        _style_axis(axis_y)

        # Qt Charts, eksen aralığını seri verisinden otomatik çıkarır; ama tüm
        # değerler aynıysa (ör. fiyat değişmediyse) min==max olur, aralık sıfır
        # genişliğe düşer ve hiçbir şey çizilmez. Bu yüzden aralığa biraz pay
        # bırakarak kendimiz belirliyoruz.
        min_val, max_val = min(values), max(values)
        if min_val == max_val:
            pad = max(abs(min_val) * 0.1, 1.0)
        else:
            pad = (max_val - min_val) * 0.1
        axis_y.setRange(min_val - pad, max_val + pad)
