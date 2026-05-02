"""
Add Device Dialog – select predefined type or custom.
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QComboBox, QSpinBox, QPushButton,
    QDialogButtonBox, QTabWidget, QWidget, QMessageBox,
)
from PyQt5.QtCore import Qt


DEVICE_PRESETS = {
    "Motor Drive (VFD)": {
        "device_type": "motor",
        "vendor_id": "0x001D",
        "product_code": "0x0054",
        "revision": "3.1",
        "product_name": "Simulated PowerFlex 525",
        "device_type_code": "0x0002",
    },
    "Encoder": {
        "device_type": "encoder",
        "vendor_id": "0x001D",
        "product_code": "0x0100",
        "revision": "1.0",
        "product_name": "Simulated Encoder",
        "device_type_code": "0x0022",
    },
    "Temperature Sensor": {
        "device_type": "temperature",
        "vendor_id": "0x0062",
        "product_code": "0x0020",
        "revision": "2.0",
        "product_name": "Simulated Temp Sensor",
        "device_type_code": "0x002B",
    },
    "Digital I/O Module": {
        "device_type": "digital_io",
        "vendor_id": "0x001D",
        "product_code": "0x0080",
        "revision": "1.5",
        "product_name": "Simulated Digital I/O",
        "device_type_code": "0x0007",
    },
    "Custom Device": {
        "device_type": "custom",
        "vendor_id": "0x0001",
        "product_code": "0x0001",
        "revision": "1.0",
        "product_name": "Custom CIP Device",
        "device_type_code": "0x0000",
    },
}


class AddDeviceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Device")
        self.setMinimumWidth(480)
        self._config = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(8)

        # Device preset selector
        self.combo_type = QComboBox()
        self.combo_type.addItems(list(DEVICE_PRESETS.keys()))
        self.combo_type.currentTextChanged.connect(self._on_preset_changed)
        form.addRow("Device Type:", self.combo_type)

        # Name
        self.edit_name = QLineEdit("Motor_Drive_1")
        form.addRow("Device Name:", self.edit_name)

        # IP
        self.edit_ip = QLineEdit("192.168.1.100")
        form.addRow("IP Address:", self.edit_ip)

        # Port
        self.spin_port = QSpinBox()
        self.spin_port.setRange(1, 65535)
        self.spin_port.setValue(44818)
        form.addRow("Port:", self.spin_port)

        # Vendor ID
        self.edit_vendor = QLineEdit("0x001D")
        form.addRow("Vendor ID:", self.edit_vendor)

        # Product Code
        self.edit_product_code = QLineEdit("0x0054")
        form.addRow("Product Code:", self.edit_product_code)

        # Revision
        self.edit_revision = QLineEdit("3.1")
        form.addRow("Revision:", self.edit_revision)

        # Serial Number
        self.edit_serial = QLineEdit("0xDEADBEEF")
        form.addRow("Serial Number:", self.edit_serial)

        # Product Name
        self.edit_product_name = QLineEdit("Simulated PowerFlex 525")
        form.addRow("Product Name:", self.edit_product_name)

        layout.addLayout(form)

        # Buttons
        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self._on_accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self._on_preset_changed(self.combo_type.currentText())

    def _on_preset_changed(self, preset_name: str):
        preset = DEVICE_PRESETS.get(preset_name, {})
        self.edit_vendor.setText(preset.get("vendor_id", "0x0001"))
        self.edit_product_code.setText(preset.get("product_code", "0x0001"))
        self.edit_revision.setText(preset.get("revision", "1.0"))
        self.edit_product_name.setText(preset.get("product_name", "Device"))
        # Suggest a name
        base = preset_name.replace(" ", "_").replace("(", "").replace(")", "")
        self.edit_name.setText(f"{base}_1")

    def _on_accept(self):
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation", "Device name is required.")
            return

        preset_name = self.combo_type.currentText()
        dtype = DEVICE_PRESETS[preset_name]["device_type"]

        self._config = {
            "device_name":   name,
            "device_type":   dtype,
            "ip_address":    self.edit_ip.text().strip(),
            "port":          self.spin_port.value(),
            "vendor_id":     self.edit_vendor.text().strip(),
            "product_code":  self.edit_product_code.text().strip(),
            "revision":      self.edit_revision.text().strip(),
            "serial_number": self.edit_serial.text().strip(),
            "product_name":  self.edit_product_name.text().strip(),
        }
        self.accept()

    def get_config(self):
        return self._config
