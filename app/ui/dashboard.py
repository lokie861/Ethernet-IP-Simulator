"""
Dashboard – left sidebar device list with status LEDs.
Fixed: item widgets no longer overlap; explicit row height ensures clean layout.
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QMenu, QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal, QSize
from PyQt5.QtGui import QColor, QFont

# ── Constants ──────────────────────────────────────────────────────────────────
ROW_HEIGHT   = 54          # fixed height for every device row
LED_SIZE     = 10          # diameter of the status circle (px)
SIDEBAR_MIN  = 230
SIDEBAR_MAX  = 320

STATUS_COLORS = {
    "online":  "#2ECC71",
    "offline": "#E74C3C",
    "fault":   "#F39C12",
    "idle":    "#8899AA",
}

DEVICE_ICONS = {
    "motor":       "⚡",
    "encoder":     "🎯",
    "temperature": "🌡️",
    "digital_io":  "💡",
    "custom":      "⚙️",
}


# ── DeviceListItem ─────────────────────────────────────────────────────────────

class DeviceListItem(QWidget):
    """
    Fixed-height row widget shown inside the QListWidget.

    Layout (left to right):
        [10px] [LED 10x10] [10px] [icon+name / ip:port stacked] [stretch] [10px]
    """

    def __init__(self, device, parent=None):
        super().__init__(parent)
        self.device = device

        # Force a fixed height so QListWidget never clips us
        self.setFixedHeight(ROW_HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 0, 10, 0)
        root.setSpacing(10)
        root.setAlignment(Qt.AlignVCenter)

        # ── LED dot ────────────────────────────────────────────────────────
        self.led = QLabel()
        self.led.setFixedSize(LED_SIZE, LED_SIZE)
        root.addWidget(self.led, 0, Qt.AlignVCenter)

        # ── Text column ────────────────────────────────────────────────────
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(3)
        text_col.setAlignment(Qt.AlignVCenter)

        dtype = device.config.get("device_type", "custom")
        icon  = DEVICE_ICONS.get(dtype, "⚙️")

        self.name_lbl = QLabel(f"{icon}  {device.name}")
        self.name_lbl.setStyleSheet(
            "font-weight: bold; font-size: 13px; color: #ECEFF4;"
            "background: transparent; border: none; padding: 0px; margin: 0px;"
        )
        self.name_lbl.setWordWrap(False)

        self.ip_lbl = QLabel(f"{device.ip_address}:{device.port}")
        self.ip_lbl.setStyleSheet(
            "color: #8899AA; font-size: 11px;"
            "background: transparent; border: none; padding: 0px; margin: 0px;"
        )
        self.ip_lbl.setWordWrap(False)

        text_col.addWidget(self.name_lbl)
        text_col.addWidget(self.ip_lbl)

        root.addLayout(text_col, 1)   # stretch=1 takes remaining width

        # Apply initial status
        self.update_status("offline")

    # ── Public API ─────────────────────────────────────────────────────────────

    def update_status(self, status: str):
        color = STATUS_COLORS.get(status, "#8899AA")
        self.led.setStyleSheet(
            f"background-color: {color};"
            f"border-radius: {LED_SIZE // 2}px;"
        )


# ── Dashboard ──────────────────────────────────────────────────────────────────

class Dashboard(QWidget):
    device_selected     = pyqtSignal(object)
    add_requested       = pyqtSignal()
    delete_requested    = pyqtSignal(str)
    start_requested     = pyqtSignal(str)
    stop_requested      = pyqtSignal(str)
    duplicate_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setMinimumWidth(SIDEBAR_MIN)
        self.setMaximumWidth(SIDEBAR_MAX)
        self._items:   dict = {}
        self._widgets: dict = {}
        self._build_ui()

    # ── Construction ───────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Header bar ─────────────────────────────────────────────────────
        hdr = QWidget()
        hdr.setFixedHeight(38)
        hdr.setStyleSheet("background-color: #15151F;")
        hdr_layout = QHBoxLayout(hdr)
        hdr_layout.setContentsMargins(12, 0, 8, 0)
        hdr_layout.setSpacing(6)

        title = QLabel("DEVICES")
        title.setStyleSheet(
            "color: #8899AA; font-size: 10px; font-weight: bold; letter-spacing: 2px;"
            "background: transparent; border: none;"
        )
        hdr_layout.addWidget(title)
        hdr_layout.addStretch()

        btn_add = QPushButton("+")
        btn_add.setFixedSize(26, 26)
        btn_add.setToolTip("Add Device (Ctrl+N)")
        btn_add.clicked.connect(self.add_requested.emit)
        btn_add.setStyleSheet(
            "QPushButton {"
            "  background: #00AEEF; color: #000; border-radius: 13px;"
            "  font-weight: bold; font-size: 16px; border: none;"
            "}"
            "QPushButton:hover  { background: #0086BB; }"
            "QPushButton:pressed{ background: #006A96; }"
        )
        hdr_layout.addWidget(btn_add)
        layout.addWidget(hdr)

        # ── Device list ────────────────────────────────────────────────────
        self.list_widget = QListWidget()
        # Zero out all built-in item padding — our widget handles all spacing
        self.list_widget.setStyleSheet(
            "QListWidget {"
            "  background-color: #15151F;"
            "  border: none;"
            "  outline: none;"
            "  padding: 0px;"
            "  margin: 0px;"
            "}"
            "QListWidget::item {"
            "  padding: 0px;"
            "  margin: 0px;"
            "  border-bottom: 1px solid #232336;"
            "  background-color: transparent;"
            "}"
            "QListWidget::item:selected {"
            "  background-color: #1A3A4A;"
            "  border-left: 3px solid #00AEEF;"
            "}"
            "QListWidget::item:hover:!selected {"
            "  background-color: #1E1E2E;"
            "}"
        )
        self.list_widget.setSpacing(0)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._context_menu)
        self.list_widget.currentRowChanged.connect(self._on_selection)
        layout.addWidget(self.list_widget)

        # ── Bottom toolbar ─────────────────────────────────────────────────
        bar = QWidget()
        bar.setFixedHeight(36)
        bar.setStyleSheet(
            "background-color: #15151F; border-top: 1px solid #3A3A5A;"
        )
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(6, 4, 6, 4)
        bar_layout.setSpacing(4)

        for label, tooltip, slot in [
            ("▶ All", "Start All Devices", self._start_all),
            ("⏹ All", "Stop All Devices",  self._stop_all),
        ]:
            btn = QPushButton(label)
            btn.setToolTip(tooltip)
            btn.setFixedHeight(26)
            btn.clicked.connect(slot)
            bar_layout.addWidget(btn)

        layout.addWidget(bar)

    # ── Device management ──────────────────────────────────────────────────────

    def add_device(self, device):
        name   = device.name
        widget = DeviceListItem(device)

        item = QListWidgetItem()
        # setSizeHint with the exact row height is the key fix —
        # without this the list squashes the custom widget
        item.setSizeHint(QSize(self.list_widget.viewport().width(), ROW_HEIGHT))

        self.list_widget.addItem(item)
        self.list_widget.setItemWidget(item, widget)

        self._items[name]   = item
        self._widgets[name] = widget

    def remove_device(self, name: str):
        item = self._items.pop(name, None)
        if item:
            row = self.list_widget.row(item)
            self.list_widget.takeItem(row)
        self._widgets.pop(name, None)

    def update_status(self, name: str, status: str):
        widget = self._widgets.get(name)
        if widget:
            widget.update_status(status)

    # ── Internal slots ─────────────────────────────────────────────────────────

    def _on_selection(self, row: int):
        item = self.list_widget.item(row)
        if item:
            widget = self.list_widget.itemWidget(item)
            if widget:
                self.device_selected.emit(widget.device)

    def current_device_name(self) -> str:
        row  = self.list_widget.currentRow()
        item = self.list_widget.item(row)
        if item:
            widget = self.list_widget.itemWidget(item)
            if widget:
                return widget.device.name
        return ""

    def _context_menu(self, pos):
        item = self.list_widget.itemAt(pos)
        if not item:
            return
        widget = self.list_widget.itemWidget(item)
        if not widget:
            return
        name = widget.device.name

        menu = QMenu(self)
        menu.addAction("▶ Start",     lambda: self.start_requested.emit(name))
        menu.addAction("⏹ Stop",      lambda: self.stop_requested.emit(name))
        menu.addSeparator()
        menu.addAction("⧉ Duplicate", lambda: self.duplicate_requested.emit(name))
        menu.addSeparator()
        act_del = menu.addAction("🗑 Delete")
        act_del.triggered.connect(lambda: self.delete_requested.emit(name))
        menu.exec_(self.list_widget.mapToGlobal(pos))

    def _start_all(self):
        for name in list(self._widgets.keys()):
            self.start_requested.emit(name)

    def _stop_all(self):
        for name in list(self._widgets.keys()):
            self.stop_requested.emit(name)