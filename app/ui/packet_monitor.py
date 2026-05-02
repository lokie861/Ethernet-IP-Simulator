"""
Packet Monitor Panel – capture, decode, and display EtherNet/IP packets.
"""
import time
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QComboBox, QLineEdit, QSplitter,
    QPlainTextEdit, QHeaderView, QFileDialog, QCheckBox,
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QColor


CMD_NAMES = {
    0x0004: "List Services",
    0x0063: "List Identity",
    0x0065: "Register Session",
    0x0066: "Unregister Session",
    0x006F: "SendRRData",
    0x0070: "SendUnitData",
}

SERVICE_NAMES = {
    0x01: "Get_Attributes_All",
    0x05: "Reset",
    0x0E: "Get_Attribute_Single",
    0x10: "Set_Attribute_Single",
    0x4B: "Multiple_Service",
    0x4C: "Forward_Open",
    0x4E: "Forward_Close",
    0x54: "Large_Forward_Open",
}

DIR_COLORS = {
    "TX":     "#00AEEF",
    "RX":     "#2ECC71",
    "TX_UDP": "#9B59B6",
    "RX_UDP": "#1ABC9C",
    "ERROR":  "#E74C3C",
}


class PacketMonitorPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._capturing = False
        self._packets = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Controls
        bar = QHBoxLayout()
        self.btn_capture = QPushButton("▶ Start Capture")
        self.btn_capture.clicked.connect(self._toggle_capture)
        bar.addWidget(self.btn_capture)

        bar.addWidget(QLabel("IP:"))
        self.edit_ip = QLineEdit()
        self.edit_ip.setPlaceholderText("filter by IP…")
        self.edit_ip.setMaximumWidth(130)
        bar.addWidget(self.edit_ip)

        bar.addWidget(QLabel("Command:"))
        self.combo_cmd = QComboBox()
        self.combo_cmd.addItem("All")
        for name in CMD_NAMES.values():
            self.combo_cmd.addItem(name)
        bar.addWidget(self.combo_cmd)

        self.chk_errors = QCheckBox("Errors only")
        bar.addWidget(self.chk_errors)

        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self._clear)
        bar.addWidget(btn_clear)

        btn_export = QPushButton("Export .pcap…")
        btn_export.clicked.connect(self._export_pcap)
        bar.addWidget(btn_export)

        bar.addStretch()
        self.lbl_count = QLabel("0 packets")
        bar.addWidget(self.lbl_count)
        layout.addLayout(bar)

        # Splitter: table | detail
        splitter = QSplitter(Qt.Vertical)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Time", "Dir", "Source", "Destination", "Command", "Length"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.itemSelectionChanged.connect(self._on_select)
        splitter.addWidget(self.table)

        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("Select a packet to see decoded details…")
        splitter.addWidget(self.detail)
        splitter.setSizes([300, 180])

        layout.addWidget(splitter)

    def _toggle_capture(self):
        self._capturing = not self._capturing
        self.btn_capture.setText("⏹ Stop Capture" if self._capturing else "▶ Start Capture")

    def add_packet(self, direction: str, src: str, dst: str, cmd_code: int, length: int, raw: bytes = b''):
        if not self._capturing:
            return

        # Apply filters
        ip_filter = self.edit_ip.text().strip()
        if ip_filter and ip_filter not in src and ip_filter not in dst:
            return

        cmd_filter = self.combo_cmd.currentText()
        cmd_name = CMD_NAMES.get(cmd_code, f"0x{cmd_code:04X}")
        if cmd_filter != "All" and cmd_name != cmd_filter:
            return

        ts = time.strftime("%H:%M:%S") + f".{int(time.time() * 1000) % 1000:03d}"
        entry = {
            "ts": ts, "dir": direction, "src": src, "dst": dst,
            "cmd_code": cmd_code, "cmd_name": cmd_name,
            "length": length, "raw": raw,
        }
        self._packets.append(entry)
        if len(self._packets) > 5000:
            self._packets.pop(0)

        row = self.table.rowCount()
        self.table.insertRow(row)
        color = QColor(DIR_COLORS.get(direction, "#ECEFF4"))

        items = [ts, direction, src, dst, cmd_name, str(length)]
        for col, text in enumerate(items):
            item = QTableWidgetItem(text)
            item.setForeground(color)
            self.table.setItem(row, col, item)

        self.lbl_count.setText(f"{len(self._packets)} packets")
        # Auto-scroll
        self.table.scrollToBottom()

    def _on_select(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._packets):
            return
        pkt = self._packets[row]
        lines = [
            f"Timestamp : {pkt['ts']}",
            f"Direction : {pkt['dir']}",
            f"Source    : {pkt['src']}",
            f"Dest      : {pkt['dst']}",
            f"Command   : {pkt['cmd_name']} (0x{pkt['cmd_code']:04X})",
            f"Length    : {pkt['length']} bytes",
            "",
            "── Raw Hex ─────────────────────────────",
        ]
        raw = pkt.get("raw", b'')
        if raw:
            lines.extend(self._hex_dump(raw))
        self.detail.setPlainText("\n".join(lines))

    def _hex_dump(self, data: bytes):
        lines = []
        for i in range(0, len(data), 16):
            chunk = data[i:i+16]
            hex_part  = " ".join(f"{b:02X}" for b in chunk)
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            lines.append(f"{i:04X}  {hex_part:<47}  {ascii_part}")
        return lines

    def _clear(self):
        self._packets.clear()
        self.table.setRowCount(0)
        self.detail.clear()
        self.lbl_count.setText("0 packets")

    def _export_pcap(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Packets", "capture.pcap",
                                              "PCAP files (*.pcap)")
        if not path:
            return
        try:
            from scapy.all import wrpcap, Raw, Ether
            packets = [Ether() / Raw(load=p.get("raw", b'')) for p in self._packets if p.get("raw")]
            wrpcap(path, packets)
        except ImportError:
            # Fallback: write raw hex log
            with open(path + ".txt", "w") as f:
                for p in self._packets:
                    f.write(f"{p['ts']} {p['dir']} {p['src']} -> {p['dst']} {p['cmd_name']}\n")
                    raw = p.get("raw", b'')
                    if raw:
                        f.write("  " + raw.hex() + "\n")
