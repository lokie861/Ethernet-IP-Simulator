"""
Logs Panel – structured log viewer with filtering and export.
"""
import logging
import time
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
    QPushButton, QComboBox, QLineEdit, QLabel, QCheckBox, QFileDialog,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QTextCharFormat, QColor, QFont

MAX_ENTRIES = 10_000

LEVEL_COLORS = {
    "DEBUG":   "#8899AA",
    "INFO":    "#A8D8A8",
    "WARNING": "#F39C12",
    "ERROR":   "#E74C3C",
}


class QtLogHandler(logging.Handler):
    """Pipe Python log records to the LogsPanel."""
    def __init__(self, callback):
        super().__init__()
        self._callback = callback
        fmt = logging.Formatter("%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
                                datefmt="%H:%M:%S")
        self.setFormatter(fmt)

    def emit(self, record):
        try:
            msg = self.format(record)
            self._callback(record.levelname, msg)
        except Exception:
            pass


class LogsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._entries = []  # (levelname, text)
        self._auto_scroll = True
        self._build_ui()
        self._install_handler()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Controls bar
        bar = QHBoxLayout()
        bar.setSpacing(6)

        bar.addWidget(QLabel("Level:"))
        self.combo_level = QComboBox()
        self.combo_level.addItems(["ALL", "DEBUG", "INFO", "WARNING", "ERROR"])
        self.combo_level.currentTextChanged.connect(self._refresh)
        bar.addWidget(self.combo_level)

        bar.addWidget(QLabel("Filter:"))
        self.edit_filter = QLineEdit()
        self.edit_filter.setPlaceholderText("keyword search…")
        self.edit_filter.textChanged.connect(self._refresh)
        bar.addWidget(self.edit_filter)

        self.chk_scroll = QCheckBox("Auto-scroll")
        self.chk_scroll.setChecked(True)
        self.chk_scroll.toggled.connect(lambda v: setattr(self, "_auto_scroll", v))
        bar.addWidget(self.chk_scroll)

        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self._clear)
        bar.addWidget(btn_clear)

        btn_export = QPushButton("Export…")
        btn_export.clicked.connect(self._export)
        bar.addWidget(btn_export)

        layout.addLayout(bar)

        self.text_area = QPlainTextEdit()
        self.text_area.setReadOnly(True)
        self.text_area.setMaximumBlockCount(MAX_ENTRIES)
        layout.addWidget(self.text_area)

    def _install_handler(self):
        self._handler = QtLogHandler(self._append_entry)
        logging.getLogger().addHandler(self._handler)

    def _append_entry(self, level: str, text: str):
        self._entries.append((level, text))
        if len(self._entries) > MAX_ENTRIES:
            self._entries.pop(0)
        # Respect current filter
        if self._should_show(level, text):
            color = LEVEL_COLORS.get(level, "#ECEFF4")
            self.text_area.appendHtml(f'<span style="color:{color}">{text}</span>')
            if self._auto_scroll:
                sb = self.text_area.verticalScrollBar()
                sb.setValue(sb.maximum())

    def _should_show(self, level: str, text: str) -> bool:
        selected = self.combo_level.currentText()
        if selected != "ALL" and level != selected:
            levels = ["DEBUG", "INFO", "WARNING", "ERROR"]
            if levels.index(level) < levels.index(selected):
                return False
        kw = self.edit_filter.text().strip().lower()
        if kw and kw not in text.lower():
            return False
        return True

    def _refresh(self):
        self.text_area.clear()
        for level, text in self._entries:
            if self._should_show(level, text):
                color = LEVEL_COLORS.get(level, "#ECEFF4")
                self.text_area.appendHtml(f'<span style="color:{color}">{text}</span>')

    def _clear(self):
        self._entries.clear()
        self.text_area.clear()

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Logs", "simulator_logs.txt",
                                              "Text files (*.txt);;CSV files (*.csv)")
        if path:
            with open(path, "w") as f:
                for _, text in self._entries:
                    f.write(text + "\n")
