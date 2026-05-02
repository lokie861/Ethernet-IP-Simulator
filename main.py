"""
EtherNet/IP Simulator – Main Entry Point
"""
import sys
import asyncio
import logging
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

# Patch for high-DPI displays
QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

try:
    import qasync
    QASYNC_AVAILABLE = True
except ImportError:
    QASYNC_AVAILABLE = False

from app.ui.main_window import MainWindow
from app.core.config_manager import ConfigManager


def setup_logging():
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler("logs/simulator.log"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main():
    setup_logging()
    log = logging.getLogger("main")
    log.info("Starting EtherNet/IP Simulator")

    app = QApplication(sys.argv)
    app.setApplicationName("EtherNet/IP Simulator")
    app.setOrganizationName("EIP-Sim")

    config = ConfigManager()

    if QASYNC_AVAILABLE:
        loop = qasync.QEventLoop(app)
        asyncio.set_event_loop(loop)
        with loop:
            window = MainWindow(config, loop)
            window.show()
            loop.run_forever()
    else:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        window = MainWindow(config, loop)
        window.show()
        sys.exit(app.exec_())


if __name__ == "__main__":
    main()
