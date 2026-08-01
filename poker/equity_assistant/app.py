"""Application bootstrap for the standalone Windows equity assistant."""

import sys
from typing import Sequence

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtWidgets import QApplication

from .ui import MainWindow


def create_application(arguments: Sequence[str] = ()) -> QApplication:
    QCoreApplication.setOrganizationName("DeeperMind")
    QCoreApplication.setApplicationName("EquityAssistant")
    app = QApplication(list(arguments))
    app.setApplicationDisplayName("德州扑克胜率助手")
    return app


def main() -> int:
    app = create_application(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
