"""
Network Settings Dialog – enumerate and select network interfaces.
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QLabel, QPushButton, QDialogButtonBox, QHeaderView,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor


class NetworkSettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Network Interface Settings")
        self.setMinimumSize(600, 320)
        self._selected_interface = ""
        self._selected_ip = ""
        self._build_ui()
        self._load_interfaces()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select the network interface to bind the simulator to:"))

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Interface", "IP Address", "Status", "Speed"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        self.lbl_warning = QLabel("")
        self.lbl_warning.setStyleSheet("color: #F39C12;")
        layout.addWidget(self.lbl_warning)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self._on_accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def _load_interfaces(self):
        self.table.setRowCount(0)
        try:
            import psutil
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for iface, addr_list in addrs.items():
                ipv4 = next((a.address for a in addr_list
                             if a.family.name in ("AF_INET", "2")), "")
                stat = stats.get(iface)
                up = stat.isup if stat else False
                speed = f"{stat.speed} Mbps" if stat and stat.speed else "—"
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(iface))
                self.table.setItem(row, 1, QTableWidgetItem(ipv4))
                status_item = QTableWidgetItem("UP" if up else "DOWN")
                status_item.setForeground(QColor("#2ECC71") if up else QColor("#E74C3C"))
                self.table.setItem(row, 2, status_item)
                self.table.setItem(row, 3, QTableWidgetItem(speed))
        except ImportError:
            self.table.insertRow(0)
            self.table.setItem(0, 0, QTableWidgetItem("0.0.0.0 (all interfaces)"))
            self.table.setItem(0, 1, QTableWidgetItem("0.0.0.0"))
            self.table.setItem(0, 2, QTableWidgetItem("—"))
            self.table.setItem(0, 3, QTableWidgetItem("—"))

    def _on_accept(self):
        row = self.table.currentRow()
        if row >= 0:
            self._selected_interface = self.table.item(row, 0).text()
            self._selected_ip = self.table.item(row, 1).text()
            status = self.table.item(row, 2).text()
            if status == "DOWN":
                self.lbl_warning.setText(
                    f"⚠ Interface '{self._selected_interface}' is DOWN. Binding may fail."
                )
                return  # Let user confirm by clicking OK again or cancel
        self.accept()

    def selected_interface(self):
        return self._selected_interface

    def selected_ip(self):
        return self._selected_ip
