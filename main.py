import os
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication

from contexter.ui import Window

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Contexter")
    app.setStyle("Fusion")
    home = os.getenv("CONTEXTER_HOME")
    window = Window(Path(home) / "settings.json" if home else None)
    window.show()
    sys.exit(app.exec())
