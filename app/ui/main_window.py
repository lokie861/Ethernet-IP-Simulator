"""
Main Window – top-level PyQt5 window wiring all panels together.
"""
import asyncio
import logging
import os
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QTabWidget, QStatusBar, QLabel, QToolBar, QAction, QMessageBox,
    QInputDialog, QFileDialog, QDialog, QFormLayout, QLineEdit,
    QDialogButtonBox,QPushButton,
)
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QKeySequence

from app.core.device_manager import DeviceManager
from app.core.config_manager import ConfigManager
from app.core.fault_simulator import FaultSimulator
from app.core.script_engine import ScriptEngine
from app.api.rest_api import APIServer
from app.ui.dashboard import Dashboard
from app.ui.device_panel import DevicePanel
from app.ui.logs_panel import LogsPanel
from app.ui.packet_monitor import PacketMonitorPanel
from app.ui.dialogs.add_device_dialog import AddDeviceDialog
from app.ui.dialogs.network_settings_dialog import NetworkSettingsDialog

log = logging.getLogger(__name__)


def _load_qss(path: str) -> str:
    if os.path.exists(path):
        with open(path) as f:
            return f.read()
    return ""


class MainWindow(QMainWindow):
    def __init__(self, config: ConfigManager, loop: asyncio.AbstractEventLoop):
        super().__init__()
        self._config = config
        self._loop = loop
        self._theme = config.get("theme", "dark")

        self.dm = DeviceManager(loop)
        self.dm.on_status_change = self._on_device_status_change
        self.fault_sim = FaultSimulator(self.dm)
        self.script_engine = ScriptEngine(self.dm)

        self._api_server = None
        if config.get("api_enabled", True):
            port = config.get("api_port", 8080)
            self._api_server = APIServer(self.dm, config, port=port)
            self._api_server.start()

        self._build_ui()
        self._apply_theme()
        self._setup_shortcuts()
        self._restore_geometry()
        self._load_saved_devices()

        # Status bar refresh
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._refresh_status_bar)
        self._status_timer.start(1000)

    # ── UI Construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        self.setWindowTitle("EtherNet/IP Simulator")
        self.setMinimumSize(1100, 700)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Main horizontal splitter: sidebar | content | properties
        h_splitter = QSplitter(Qt.Horizontal)

        # ── Sidebar (Dashboard) ───────────────────────────────────────────
        self.dashboard = Dashboard()
        self.dashboard.add_requested.connect(self._add_device)
        self.dashboard.delete_requested.connect(self._delete_device)
        self.dashboard.start_requested.connect(self.dm.start_device)
        self.dashboard.stop_requested.connect(self.dm.stop_device)
        self.dashboard.device_selected.connect(self._on_device_selected)
        self.dashboard.duplicate_requested.connect(self._duplicate_device)
        h_splitter.addWidget(self.dashboard)

        # ── Centre: content + bottom pane ─────────────────────────────────
        centre = QWidget()
        centre_layout = QVBoxLayout(centre)
        centre_layout.setContentsMargins(0, 0, 0, 0)
        centre_layout.setSpacing(0)

        # Placeholder for future grid/canvas
        self.content_label = QLabel("Select a device from the sidebar to view details.")
        self.content_label.setAlignment(Qt.AlignCenter)
        self.content_label.setStyleSheet("color: #8899AA; font-size: 14px;")
        centre_layout.addWidget(self.content_label, 1)

        # ── Bottom pane: logs / packet monitor ────────────────────────────
        v_splitter = QSplitter(Qt.Vertical)
        v_splitter.addWidget(centre)

        bottom_tabs = QTabWidget()
        bottom_tabs.setTabPosition(QTabWidget.South)
        self.logs_panel = LogsPanel()
        self.packet_monitor = PacketMonitorPanel()
        bottom_tabs.addTab(self.logs_panel, "📋 Logs")
        bottom_tabs.addTab(self.packet_monitor, "📡 Packet Monitor")
        v_splitter.addWidget(bottom_tabs)
        v_splitter.setSizes([500, 220])

        h_splitter.addWidget(v_splitter)

        # ── Right: Device Panel ────────────────────────────────────────────
        self.device_panel = DevicePanel()
        self.device_panel.fault_requested.connect(self._on_panel_action)
        h_splitter.addWidget(self.device_panel)

        h_splitter.setSizes([240, 600, 320])
        root.addWidget(h_splitter)

        # ── Toolbar ───────────────────────────────────────────────────────
        self._build_toolbar()

        # ── Status Bar ────────────────────────────────────────────────────
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.sb_connections = QLabel("Connections: 0")
        self.sb_devices     = QLabel("Devices: 0")
        self.sb_interface   = QLabel("Interface: —")
        self.sb_api         = QLabel("")
        for w in [self.sb_devices, self.sb_connections, self.sb_interface, self.sb_api]:
            self.status_bar.addPermanentWidget(w)

    def _build_toolbar(self):
        tb = QToolBar("Main Toolbar")
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        self.addToolBar(tb)

        act_add = QAction("➕ Add Device", self)
        act_add.setToolTip("Add a new device (Ctrl+N)")
        act_add.triggered.connect(self._add_device)
        tb.addAction(act_add)

        act_del = QAction("🗑 Delete", self)
        act_del.setToolTip("Delete selected device (Del)")
        act_del.triggered.connect(self._delete_selected)
        tb.addAction(act_del)

        tb.addSeparator()

        act_start_all = QAction("▶ Start All", self)
        act_start_all.triggered.connect(self.dm.start_all)
        tb.addAction(act_start_all)

        act_stop_all = QAction("⏹ Stop All", self)
        act_stop_all.triggered.connect(self.dm.stop_all)
        tb.addAction(act_stop_all)

        tb.addSeparator()

        act_save = QAction("💾 Save All", self)
        act_save.setToolTip("Save all device configurations")
        act_save.triggered.connect(self._save_all)
        tb.addAction(act_save)

        act_export = QAction("📤 Export", self)
        act_export.triggered.connect(self._export_all)
        tb.addAction(act_export)

        act_import = QAction("📥 Import", self)
        act_import.triggered.connect(self._import_configs)
        tb.addAction(act_import)

        tb.addSeparator()

        act_net = QAction("🌐 Network", self)
        act_net.setToolTip("Network Interface Settings")
        act_net.triggered.connect(self._network_settings)
        tb.addAction(act_net)

        act_theme = QAction("🎨 Theme", self)
        act_theme.setToolTip("Toggle dark/light theme")
        act_theme.triggered.connect(self._toggle_theme)
        tb.addAction(act_theme)

        act_script = QAction("📜 Script", self)
        act_script.setToolTip("Run a Python control script")
        act_script.triggered.connect(self._run_script)
        tb.addAction(act_script)

    def _setup_shortcuts(self):
        from PyQt5.QtWidgets import QShortcut
        QShortcut(QKeySequence("Ctrl+N"), self, self._add_device)
        QShortcut(QKeySequence("Delete"), self, self._delete_selected)
        QShortcut(QKeySequence("F5"),     self, self._refresh_all)

    # ── Device Actions ────────────────────────────────────────────────────────

    def _add_device(self):
        dlg = AddDeviceDialog(self)
        if dlg.exec_() == AddDeviceDialog.Accepted:
            cfg = dlg.get_config()
            if cfg:
                try:
                    device = self.dm.add_device(cfg)
                    self._config.save_device(cfg)
                    self.dashboard.add_device(device)
                    self._refresh_status_bar()
                    log.info("Device '%s' added", cfg["device_name"])
                except ValueError as e:
                    QMessageBox.warning(self, "Duplicate Name", str(e))

    def _delete_device(self, name: str):
        reply = QMessageBox.question(
            self, "Delete Device",
            f"Delete device '{name}'?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.dm.remove_device(name)
            self._config.delete_device(name)
            self.dashboard.remove_device(name)
            self.device_panel.set_device(None)
            self._refresh_status_bar()

    def _delete_selected(self):
        name = self.dashboard.current_device_name()
        if name:
            self._delete_device(name)

    def _duplicate_device(self, name: str):
        new_name, ok = QInputDialog.getText(self, "Duplicate Device",
                                            "New device name:", text=f"{name}_copy")
        if not ok or not new_name.strip():
            return
        new_ip, ok2 = QInputDialog.getText(self, "Duplicate Device",
                                           "New IP address:", text="192.168.1.200")
        if not ok2:
            return
        try:
            device = self.dm.duplicate_device(name, new_name.strip(), new_ip.strip())
            self._config.save_device(device.config)
            self.dashboard.add_device(device)
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))

    def _on_device_selected(self, device):
        self.device_panel.set_device(device)
        self.content_label.setText(
            f"Device: {device.name}  •  {device.ip_address}:{device.port}  •  "
            f"{device.config.get('device_type','').upper()}"
        )

    def _on_device_status_change(self, name: str, status: str):
        self.dashboard.update_status(name, status)

    def _on_panel_action(self, device_name: str, action: str, value):
        """Handle start/stop signals from DevicePanel control buttons."""
        if action == "_start":
            self.dm.start_device(device_name)
        elif action == "_stop":
            self.dm.stop_device(device_name)

    # ── Persistence ───────────────────────────────────────────────────────────

    def _save_all(self):
        for device in self.dm.all_devices():
            self._config.save_device(device.config)
        self.status_bar.showMessage("All configurations saved.", 3000)

    def _export_all(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export All Devices",
                                              "devices_export.zip", "ZIP archive (*.zip)")
        if path:
            self._config.export_all(path)
            self.status_bar.showMessage(f"Exported to {path}", 3000)

    def _import_configs(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Device Configs",
                                              "", "ZIP archive (*.zip);;JSON (*.json)")
        if not path:
            return
        if path.endswith(".zip"):
            configs = self._config.import_archive(path)
        else:
            import json
            with open(path) as f:
                configs = [json.load(f)]
        for cfg in configs:
            try:
                device = self.dm.add_device(cfg)
                self.dashboard.add_device(device)
            except ValueError:
                pass
        self.status_bar.showMessage(f"Imported {len(configs)} device(s).", 3000)

    def _load_saved_devices(self):
        configs = self._config.load_all_devices()
        for cfg in configs:
            try:
                device = self.dm.add_device(cfg)
                self.dashboard.add_device(device)
                if self._config.get("auto_start", False):
                    self.dm.start_device(device.name)
            except Exception as e:
                log.warning("Failed to load device: %s", e)
        log.info("Loaded %d saved device(s)", len(configs))

    # ── Settings ──────────────────────────────────────────────────────────────

    def _network_settings(self):
        dlg = NetworkSettingsDialog(self)
        if dlg.exec_() == NetworkSettingsDialog.Accepted:
            iface = dlg.selected_interface()
            ip    = dlg.selected_ip()
            self._config.set("selected_interface", iface)
            self.sb_interface.setText(f"Interface: {iface} ({ip})")

    def _toggle_theme(self):
        self._theme = "light" if self._theme == "dark" else "dark"
        self._config.set("theme", self._theme)
        self._apply_theme()

    def _apply_theme(self):
        base = os.path.dirname(__file__)
        if self._theme == "dark":
            qss = _load_qss(os.path.join(base, "styles", "dark_theme.qss"))
        else:
            qss = _load_qss(os.path.join(base, "styles", "light_theme.qss"))
        self.setStyleSheet(qss)

    def _run_script(self):
        from PyQt5.QtWidgets import QTextEdit
        dlg = QDialog(self)
        dlg.setWindowTitle("Python Script Runner")
        dlg.setMinimumSize(560, 380)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel("Enter Python code (use 'dm' for DeviceManager, 'devices' dict):"))
        editor = QTextEdit()
        editor.setPlaceholderText("# e.g.\n# devices['Motor_1'].start_motor(900)")
        editor.setStyleSheet("font-family: Consolas, monospace; font-size: 13px;")
        layout.addWidget(editor)
        out = QTextEdit()
        out.setReadOnly(True)
        out.setMaximumHeight(120)
        layout.addWidget(QLabel("Output:"))
        layout.addWidget(out)
        btn_run = QPushButton("▶ Run")
        btn_run.clicked.connect(lambda: out.setPlainText(
            self.script_engine.run_python(editor.toPlainText())
        ))
        layout.addWidget(btn_run)
        dlg.exec_()

    # ── Refresh ───────────────────────────────────────────────────────────────

    def _refresh_all(self):
        for device in self.dm.all_devices():
            self.dashboard.update_status(device.name, device.get_status())

    def _refresh_status_bar(self):
        devices = self.dm.all_devices()
        total_sessions = sum(d.session_count() for d in devices)
        self.sb_devices.setText(f"Devices: {len(devices)}")
        self.sb_connections.setText(f"Sessions: {total_sessions}")
        if self._api_server:
            self.sb_api.setText(f"API: :{self._api_server.port}")

    def _restore_geometry(self):
        geo = self._config.get("window_geometry")
        if geo:
            try:
                from PyQt5.QtCore import QByteArray
                self.restoreGeometry(QByteArray.fromHex(geo.encode()))
            except Exception:
                pass

    # ── Close ─────────────────────────────────────────────────────────────────

    def closeEvent(self, event):
        self._config.set("window_geometry", bytes(self.saveGeometry()).hex())
        self.dm.stop_all()
        if self._api_server:
            self._api_server.stop()
        event.accept()
