"""
Device Panel – right-side panel showing device details, live attributes,
CIP addressing (Class / Instance / Attribute IDs), controls, fault injection,
and active connections.
"""
import time
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QTableWidget,
    QTableWidgetItem, QLabel, QPushButton, QGroupBox, QFormLayout,
    QHeaderView, QDoubleSpinBox, QComboBox, QFrame,
    QSpinBox, QApplication, QMenu, QAction, QToolButton, QSizePolicy,
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QCursor


# ── Colour palette ─────────────────────────────────────────────────────────────
STATUS_COLORS = {
    "online":  "#2ECC71",
    "offline": "#E74C3C",
    "fault":   "#F39C12",
    "idle":    "#8899AA",
}

ACCESS_COLORS = {
    "read-only":  "#8899AA",
    "write-only": "#F39C12",
    "read-write": "#ECEFF4",
}

# Column indices for the attributes table
COL_CLASS    = 0
COL_INSTANCE = 1
COL_ATTR_ID  = 2
COL_NAME     = 3
COL_TYPE     = 4
COL_ACCESS   = 5
COL_VALUE    = 6
COL_CIP_PATH = 7

ATTR_COLUMNS = ["Class ID", "Instance", "Attr ID", "Name", "Type", "Access", "Value", "CIP Path"]


# ── StatusLED ─────────────────────────────────────────────────────────────────

class StatusLED(QLabel):
    """Pulsing / blinking coloured dot."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self._state = "offline"
        self._blink = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(600)
        self._update_style()

    def set_state(self, state: str):
        self._state = state
        self._update_style()

    def _tick(self):
        if self._state in ("fault", "online"):
            self._blink = not self._blink
            self._update_style()

    def _update_style(self):
        color = STATUS_COLORS.get(self._state, "#8899AA")
        alpha = "1.0" if self._blink or self._state == "offline" else "0.45"
        self.setStyleSheet(
            f"background-color: {color}; border-radius: 7px;"
            f"opacity: {alpha}; border: 1px solid rgba(0,0,0,0.3);"
        )


# ── CIP Info Banner ────────────────────────────────────────────────────────────

class CIPInfoBanner(QFrame):
    """
    Compact bar above the attributes table showing the device-level
    Class ID and Instance ID used for all CIP requests to this device object.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(
            "QFrame { background-color: #12122A; border: 1px solid #3A3A5A;"
            "border-radius: 4px; padding: 0px; }"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(24)

        def _kv(key: str, val_attr: str):
            lbl_key = QLabel(key)
            lbl_key.setStyleSheet("color: #8899AA; font-size: 11px; font-weight: bold;")
            lbl_val = QLabel("—")
            lbl_val.setStyleSheet(
                "color: #00AEEF; font-size: 13px; font-weight: bold; font-family: Consolas, monospace;"
            )
            layout.addWidget(lbl_key)
            layout.addWidget(lbl_val)
            setattr(self, val_attr, lbl_val)

        _kv("CLASS ID",   "lbl_class")
        _kv("INSTANCE",   "lbl_instance")
        _kv("OBJECT TYPE","lbl_obj_type")

        layout.addStretch()

        # Small copy-all button
        btn = QToolButton()
        btn.setText("⧉ Copy CIP Info")
        btn.setToolTip("Copy Class ID, Instance ID to clipboard")
        btn.setStyleSheet(
            "QToolButton { color: #8899AA; font-size: 11px; border: none; background: transparent; }"
            "QToolButton:hover { color: #00AEEF; }"
        )
        btn.clicked.connect(self._copy_info)
        layout.addWidget(btn)

        self._info_text = ""

    def update(self, class_id: int, instance_id: int, obj_type: str):
        self.lbl_class.setText(f"0x{class_id:02X}  ({class_id})")
        self.lbl_instance.setText(f"0x{instance_id:02X}  ({instance_id})")
        self.lbl_obj_type.setText(obj_type)
        self._info_text = (
            f"Class ID: 0x{class_id:02X} ({class_id})\n"
            f"Instance ID: 0x{instance_id:02X} ({instance_id})\n"
            f"Object Type: {obj_type}"
        )

    def _copy_info(self):
        QApplication.clipboard().setText(self._info_text)


# ── DevicePanel ────────────────────────────────────────────────────────────────

class DevicePanel(QWidget):
    fault_requested   = pyqtSignal(str, str, object)   # device_name, action, value
    attribute_changed = pyqtSignal(str, int, object)   # device_name, attr_id, value

    def __init__(self, parent=None):
        super().__init__(parent)
        self._device = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_live)
        self._timer.start(300)
        self._build_ui()

    # ── UI Construction ────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Header row
        hdr = QHBoxLayout()
        self.led = StatusLED()
        hdr.addWidget(self.led)
        self.lbl_name = QLabel("No device selected")
        self.lbl_name.setStyleSheet("font-size: 15px; font-weight: bold; color: #00AEEF;")
        hdr.addWidget(self.lbl_name)
        hdr.addStretch()
        self.lbl_status = QLabel("—")
        self.lbl_status.setStyleSheet("color: #8899AA;")
        hdr.addWidget(self.lbl_status)
        layout.addLayout(hdr)

        # Tabs
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.tabs.addTab(self._build_overview_tab(),    "Overview")
        self.tabs.addTab(self._build_attributes_tab(),  "Attributes")
        self.tabs.addTab(self._build_controls_tab(),    "Controls")
        self.tabs.addTab(self._build_faults_tab(),      "Fault Injection")
        self.tabs.addTab(self._build_connections_tab(), "Connections")

    # ── Overview Tab ──────────────────────────────────────────────────────────

    def _build_overview_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Device identity group
        id_grp = QGroupBox("Device Identity")
        id_form = QFormLayout(id_grp)
        id_form.setSpacing(6)
        self.ov_name     = QLabel("—")
        self.ov_type     = QLabel("—")
        self.ov_ip       = QLabel("—")
        self.ov_port     = QLabel("—")
        self.ov_vendor   = QLabel("—")
        self.ov_product  = QLabel("—")
        self.ov_revision = QLabel("—")
        self.ov_serial   = QLabel("—")
        self.ov_uptime   = QLabel("—")
        self.ov_sessions = QLabel("—")
        for lbl, widget in [
            ("Name:",           self.ov_name),
            ("Type:",           self.ov_type),
            ("IP Address:",     self.ov_ip),
            ("TCP Port:",       self.ov_port),
            ("Vendor ID:",      self.ov_vendor),
            ("Product Name:",   self.ov_product),
            ("Revision:",       self.ov_revision),
            ("Serial Number:",  self.ov_serial),
            ("Uptime:",         self.ov_uptime),
            ("Active Sessions:",self.ov_sessions),
        ]:
            id_form.addRow(QLabel(lbl), widget)
        layout.addWidget(id_grp)

        # CIP addressing group
        cip_grp = QGroupBox("CIP Standard Objects")
        cip_form = QFormLayout(cip_grp)
        cip_form.setSpacing(6)

        def _mono(text="—"):
            lbl = QLabel(text)
            lbl.setStyleSheet(
                "color: #00AEEF; font-family: Consolas, monospace; font-size: 12px;"
            )
            return lbl

        self.ov_identity_path  = _mono()
        self.ov_assembly_in    = _mono()
        self.ov_assembly_out   = _mono()
        self.ov_conn_mgr_path  = _mono()
        self.ov_tcpip_path     = _mono()

        for lbl, widget in [
            ("Identity Object:",       self.ov_identity_path),
            ("Assembly Input:",        self.ov_assembly_in),
            ("Assembly Output:",       self.ov_assembly_out),
            ("Connection Manager:",    self.ov_conn_mgr_path),
            ("TCP/IP Interface:",      self.ov_tcpip_path),
        ]:
            cip_form.addRow(QLabel(lbl), widget)

        layout.addWidget(cip_grp)
        layout.addStretch()
        return w

    # ── Attributes Tab ─────────────────────────────────────────────────────────

    def _build_attributes_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # CIP address banner
        self.cip_banner = CIPInfoBanner()
        layout.addWidget(self.cip_banner)

        # Legend row
        legend = QHBoxLayout()
        legend.setSpacing(16)
        for color, text in [
            ("#ECEFF4", "● Read-Write"),
            ("#8899AA", "● Read-Only"),
            ("#F39C12", "● Write-Only"),
        ]:
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color: {color}; font-size: 11px;")
            legend.addWidget(lbl)
        legend.addStretch()

        copy_btn = QPushButton("⧉ Copy Table")
        copy_btn.setFixedHeight(24)
        copy_btn.setToolTip("Copy entire attribute table to clipboard")
        copy_btn.clicked.connect(self._copy_attr_table)
        legend.addWidget(copy_btn)
        layout.addLayout(legend)

        # Table: Class | Instance | Attr ID | Name | Type | Access | Value | CIP Path
        self.attr_table = QTableWidget(0, len(ATTR_COLUMNS))
        self.attr_table.setHorizontalHeaderLabels(ATTR_COLUMNS)

        hdr = self.attr_table.horizontalHeader()
        # Fixed-width columns
        hdr.setSectionResizeMode(COL_CLASS,    QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(COL_INSTANCE, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(COL_ATTR_ID,  QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(COL_NAME,     QHeaderView.Stretch)
        hdr.setSectionResizeMode(COL_TYPE,     QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(COL_ACCESS,   QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(COL_VALUE,    QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(COL_CIP_PATH, QHeaderView.Stretch)

        self.attr_table.setAlternatingRowColors(True)
        self.attr_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.attr_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.attr_table.verticalHeader().setDefaultSectionSize(26)
        self.attr_table.verticalHeader().setVisible(False)

        # Right-click context menu
        self.attr_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.attr_table.customContextMenuRequested.connect(self._attr_context_menu)

        layout.addWidget(self.attr_table)

        # Usage hint
        hint = QLabel(
            "Right-click any row to copy the CIP path  •  "
            "Path format:  IP : Port , Class , Instance , Attribute"
        )
        hint.setStyleSheet("color: #8899AA; font-size: 10px; padding: 2px 4px;")
        layout.addWidget(hint)

        return w

    # ── Controls Tab ──────────────────────────────────────────────────────────

    def _build_controls_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        grp = QGroupBox("Device Control")
        g_layout = QVBoxLayout(grp)

        btn_row = QHBoxLayout()
        self.btn_start_dev = QPushButton("▶ Start")
        self.btn_start_dev.setObjectName("btn_start")
        self.btn_start_dev.clicked.connect(self._on_start)
        btn_row.addWidget(self.btn_start_dev)

        self.btn_stop_dev = QPushButton("⏹ Stop")
        self.btn_stop_dev.setObjectName("btn_stop")
        self.btn_stop_dev.clicked.connect(self._on_stop)
        btn_row.addWidget(self.btn_stop_dev)
        g_layout.addLayout(btn_row)

        # Motor-specific controls
        self.motor_grp = QGroupBox("Motor Controls")
        m_layout = QFormLayout(self.motor_grp)
        self.spin_speed = QDoubleSpinBox()
        self.spin_speed.setRange(0, 1800)
        self.spin_speed.setValue(600)
        self.spin_speed.setSuffix(" RPM")
        m_layout.addRow("Set Speed:", self.spin_speed)
        mrow = QHBoxLayout()
        btn_run  = QPushButton("Start Motor"); btn_run.setObjectName("btn_start")
        btn_stop = QPushButton("Stop Motor");  btn_stop.setObjectName("btn_stop")
        btn_run.clicked.connect(self._motor_start)
        btn_stop.clicked.connect(self._motor_stop)
        mrow.addWidget(btn_run); mrow.addWidget(btn_stop)
        m_layout.addRow(mrow)
        self.motor_grp.setVisible(False)
        g_layout.addWidget(self.motor_grp)

        layout.addWidget(grp)
        layout.addStretch()
        return w

    # ── Fault Injection Tab ────────────────────────────────────────────────────

    def _build_faults_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        grp = QGroupBox("Fault Injection")
        g_layout = QFormLayout(grp)

        self.combo_fault = QComboBox()
        self.combo_fault.addItems(["disconnect", "timeout", "delay_ms", "invalid_cip", "cip_error_status"])
        g_layout.addRow("Fault Type:", self.combo_fault)

        self.spin_fault_val = QSpinBox()
        self.spin_fault_val.setRange(0, 10000)
        self.spin_fault_val.setValue(500)
        g_layout.addRow("Value (ms / code):", self.spin_fault_val)

        row = QHBoxLayout()
        btn_inject = QPushButton("⚡ Inject Fault"); btn_inject.setObjectName("btn_fault")
        btn_clear  = QPushButton("Clear Faults")
        btn_inject.clicked.connect(self._inject_fault)
        btn_clear.clicked.connect(self._clear_faults)
        row.addWidget(btn_inject); row.addWidget(btn_clear)
        g_layout.addRow(row)
        layout.addWidget(grp)

        net_grp = QGroupBox("Network Simulation")
        n_layout = QFormLayout(net_grp)
        self.spin_latency = QSpinBox()
        self.spin_latency.setRange(0, 5000); self.spin_latency.setSuffix(" ms")
        self.spin_jitter = QSpinBox()
        self.spin_jitter.setRange(0, 500);   self.spin_jitter.setSuffix(" ms")
        n_layout.addRow("Latency:", self.spin_latency)
        n_layout.addRow("Jitter:",  self.spin_jitter)
        btn_net = QPushButton("Apply Network Sim")
        btn_net.clicked.connect(self._apply_network_sim)
        n_layout.addRow(btn_net)
        layout.addWidget(net_grp)
        layout.addStretch()
        return w

    # ── Connections Tab ────────────────────────────────────────────────────────

    def _build_connections_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(4, 4, 4, 4)
        self.conn_table = QTableWidget(0, 5)
        self.conn_table.setHorizontalHeaderLabels(
            ["Serial", "OT Conn ID", "TO Conn ID", "RPI (µs)", "Uptime"]
        )
        self.conn_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.conn_table.setAlternatingRowColors(True)
        self.conn_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.conn_table.verticalHeader().setVisible(False)
        layout.addWidget(self.conn_table)
        return w

    # ── Public API ─────────────────────────────────────────────────────────────

    def set_device(self, device):
        self._device = device
        if device is None:
            self.lbl_name.setText("No device selected")
            self.lbl_status.setText("—")
            self.led.set_state("offline")
            return
        self._populate_overview()
        self._populate_attributes()
        dtype = device.config.get("device_type", "")
        self.motor_grp.setVisible(dtype == "motor")

    # ── Live Refresh (timer) ───────────────────────────────────────────────────

    def _refresh_live(self):
        if not self._device:
            return

        status = self._device.get_status()
        self.led.set_state(status)
        self.lbl_status.setText(status.upper())
        self.lbl_status.setStyleSheet(
            f"color: {STATUS_COLORS.get(status, '#8899AA')}; font-weight: bold;"
        )

        # Uptime
        ut = int(self._device.uptime())
        h, m, s = ut // 3600, (ut % 3600) // 60, ut % 60
        self.ov_uptime.setText(f"{h:02d}:{m:02d}:{s:02d}")
        self.ov_sessions.setText(str(self._device.session_count()))

        # Refresh live values in the attributes table (COL_VALUE column only)
        obj = self._device.device_object
        if obj:
            for row, (attr_id, attr) in enumerate(obj.attributes().items()):
                if row < self.attr_table.rowCount():
                    val = attr.value
                    display = f"{val:.3f}" if isinstance(val, float) else str(val)
                    item = self.attr_table.item(row, COL_VALUE)
                    if item:
                        item.setText(display)

        # Connections
        conns = self._device.conn_mgr.get_connections()
        self.conn_table.setRowCount(len(conns))
        for row, c in enumerate(conns):
            age = time.time() - c.created_at
            for col, text in enumerate([
                f"0x{c.connection_serial:04X}",
                f"0x{c.ot_connection_id:08X}",
                f"0x{c.to_connection_id:08X}",
                str(c.rpi_ot),
                f"{age:.1f}s",
            ]):
                self.conn_table.setItem(row, col, QTableWidgetItem(text))

    # ── Populate Helpers ───────────────────────────────────────────────────────

    def _populate_overview(self):
        d   = self._device
        cfg = d.config
        self.lbl_name.setText(d.name)
        self.ov_name.setText(d.name)
        self.ov_type.setText(cfg.get("device_type", "—").upper())
        self.ov_ip.setText(d.ip_address)
        self.ov_port.setText(str(d.port))
        self.ov_vendor.setText(cfg.get("vendor_id", "—"))
        self.ov_product.setText(cfg.get("product_name", "—"))
        self.ov_revision.setText(cfg.get("revision", "—"))
        self.ov_serial.setText(cfg.get("serial_number", "—"))

        ip   = d.ip_address
        port = d.port

        # Standard object CIP paths
        self.ov_identity_path.setText(f"{ip}:{port}  →  Class 0x01 / Instance 0x01")
        self.ov_conn_mgr_path.setText(f"{ip}:{port}  →  Class 0x06 / Instance 0x01")
        self.ov_tcpip_path.setText(   f"{ip}:{port}  →  Class 0xF5 / Instance 0x01")

        obj = d.device_object
        if obj:
            inp_inst = 0x64
            out_inst = 0xC8
            for inst_id in d.assembly._instances:
                if inst_id <= 0x96:
                    inp_inst = inst_id
                else:
                    out_inst = inst_id
            self.ov_assembly_in.setText(
                f"{ip}:{port}  →  Class 0x04 / Instance 0x{inp_inst:02X}"
            )
            self.ov_assembly_out.setText(
                f"{ip}:{port}  →  Class 0x04 / Instance 0x{out_inst:02X}"
            )
        else:
            self.ov_assembly_in.setText("—")
            self.ov_assembly_out.setText("—")

    def _populate_attributes(self):
        """Fill the attributes table with Class ID, Instance ID, Attr ID, Name,
        Type, Access, Value, and the ready-to-use CIP path string."""
        self.attr_table.setRowCount(0)

        obj = self._device.device_object
        if not obj:
            self.cip_banner.update(0, 0, "—")
            return

        class_id    = obj.class_id
        instance_id = obj.instance_id
        ip          = self._device.ip_address
        port        = self._device.port

        # Resolve a friendly object type label
        OBJECT_TYPES = {
            0x70: "Motor Drive", 0x71: "Encoder",
            0x72: "Temperature Sensor", 0x73: "Digital I/O",
            0x64: "Custom Object",
        }
        obj_type = OBJECT_TYPES.get(class_id, f"Device Object (0x{class_id:02X})")

        # Update the CIP banner
        self.cip_banner.update(class_id, instance_id, obj_type)

        for attr_id, attr in obj.attributes().items():
            row = self.attr_table.rowCount()
            self.attr_table.insertRow(row)

            # Build the CIP path string used by SCADA/HMI tools:
            #   ip:port, Class, Instance, Attribute
            cip_path = (
                f"{ip}:{port}, "
                f"0x{class_id:02X}, "
                f"0x{instance_id:02X}, "
                f"0x{attr_id:02X}"
            )

            val = attr.value
            display_val = f"{val:.3f}" if isinstance(val, float) else str(val)

            col_data = [
                (COL_CLASS,    f"0x{class_id:02X}"),
                (COL_INSTANCE, f"0x{instance_id:02X}"),
                (COL_ATTR_ID,  f"0x{attr_id:02X}"),
                (COL_NAME,     attr.name),
                (COL_TYPE,     attr.dtype),
                (COL_ACCESS,   attr.access),
                (COL_VALUE,    display_val),
                (COL_CIP_PATH, cip_path),
            ]

            fg = QColor(ACCESS_COLORS.get(attr.access, "#ECEFF4"))

            for col, text in col_data:
                item = QTableWidgetItem(text)
                item.setForeground(fg)

                # Class / Instance cols: muted blue — they're the same for all rows
                if col in (COL_CLASS, COL_INSTANCE):
                    item.setForeground(QColor("#5599CC"))

                # Attr ID col: accent colour
                if col == COL_ATTR_ID:
                    item.setForeground(QColor("#00AEEF"))
                    f = item.font(); f.setBold(True); item.setFont(f)

                # CIP Path col: monospace, slightly muted
                if col == COL_CIP_PATH:
                    item.setForeground(QColor("#A0BFD0"))
                    f = item.font()
                    f.setFamily("Consolas, JetBrains Mono, Courier New")
                    item.setFont(f)

                # Value col: always bright white
                if col == COL_VALUE:
                    item.setForeground(QColor("#ECEFF4"))
                    f = item.font(); f.setBold(True); item.setFont(f)

                self.attr_table.setItem(row, col, item)

    # ── Context Menu for Attributes Table ─────────────────────────────────────

    def _attr_context_menu(self, pos):
        row = self.attr_table.rowAt(pos.y())
        if row < 0:
            return

        def _cell(col):
            item = self.attr_table.item(row, col)
            return item.text() if item else ""

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #2A2A3E; color: #ECEFF4; border: 1px solid #3A3A5A; }"
            "QMenu::item:selected { background: #00AEEF; color: #1E1E2E; }"
        )

        act_path = menu.addAction(f"⧉  Copy CIP Path    {_cell(COL_CIP_PATH)}")
        act_path.triggered.connect(lambda: QApplication.clipboard().setText(_cell(COL_CIP_PATH)))

        act_attr = menu.addAction(f"⧉  Copy Attr ID     {_cell(COL_ATTR_ID)}")
        act_attr.triggered.connect(lambda: QApplication.clipboard().setText(_cell(COL_ATTR_ID)))

        act_class = menu.addAction(f"⧉  Copy Class ID    {_cell(COL_CLASS)}")
        act_class.triggered.connect(lambda: QApplication.clipboard().setText(_cell(COL_CLASS)))

        menu.addSeparator()
        act_row = menu.addAction("⧉  Copy Full Row (tab-separated)")
        row_text = "\t".join(
            (self.attr_table.item(row, c).text() if self.attr_table.item(row, c) else "")
            for c in range(len(ATTR_COLUMNS))
        )
        act_row.triggered.connect(lambda: QApplication.clipboard().setText(row_text))

        menu.exec_(QCursor.pos())

    def _copy_attr_table(self):
        """Copy the entire attribute table as TSV to the clipboard."""
        lines = ["\t".join(ATTR_COLUMNS)]
        for row in range(self.attr_table.rowCount()):
            cells = []
            for col in range(len(ATTR_COLUMNS)):
                item = self.attr_table.item(row, col)
                cells.append(item.text() if item else "")
            lines.append("\t".join(cells))
        QApplication.clipboard().setText("\n".join(lines))

    # ── Button Handlers ────────────────────────────────────────────────────────

    def _on_start(self):
        if self._device:
            self.fault_requested.emit(self._device.name, "_start", None)

    def _on_stop(self):
        if self._device:
            self.fault_requested.emit(self._device.name, "_stop", None)

    def _motor_start(self):
        if self._device and hasattr(self._device, "start_motor"):
            self._device.start_motor(self.spin_speed.value())

    def _motor_stop(self):
        if self._device and hasattr(self._device, "stop_motor"):
            self._device.stop_motor()

    def _inject_fault(self):
        if not self._device:
            return
        fault = self.combo_fault.currentText()
        value = self.spin_fault_val.value() if fault in ("delay_ms", "cip_error_status") else True
        self._device.inject_fault(fault, value=value)

    def _clear_faults(self):
        if self._device:
            self._device.clear_fault()

    def _apply_network_sim(self):
        if not self._device:
            return
        lat = self.spin_latency.value()
        if lat > 0:
            self._device.inject_fault("delay_ms", value=lat)
        else:
            self._device.clear_fault("delay_ms")