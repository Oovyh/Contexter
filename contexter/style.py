from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

LOGO = """<rect width="24" height="24" rx="6" fill="#435bef"/>
<path fill="#a5d9ff" d="M4 8l8-4 8 4-8 4z"/>
<path fill="#fff" d="M4 11l8 4 8-4v3l-8 4-8-4z"/>
<path fill="#a5d9ff" d="M6 17l6 3 6-3-6 5z"/>"""
GLYPHS = {
    "Report": "M6 3h8l5 5v13H6z M14 3v6h5 M9 13h7 M9 17h5",
    "Changes": "M6 8v9 M6 13c11 0 12-1 12-6 M3 5a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M3 20a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M15 5a3 3 0 1 0 6 0a3 3 0 1 0-6 0",
    "History": "M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v6l4 2",
    "Settings": "M3 6h4m4 0h10M3 17h10m4 0h4 M7 3h4v6H7z M13 14h4v6h-4z",
    "remove": "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    "folder": "M2 5h8l2 3h10v12H2z",
    "copy": "M9 8h11v13H9z M5 16H3V3h12v2",
    "scan": "M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M2 12h20",
    "zip": "M3 7l9-4 9 4v11l-9 4-9-4z M3 7l9 4 9-4 M12 11v11 M8 5l9 4",
    "plus": "M5 12h14M12 5v14",
    "lock": "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3",
    "search": "M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0 M15 15l6 6",
    "paste": "M8 5H4v16h16V5h-4 M8 3h8v5H8z M8 12h8 M8 16h6",
}


def icon(key, color="#54647b", size=32):
    content = (
        LOGO
        if key == "logo"
        else f'<path d="{GLYPHS[key]}" stroke="{color}" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    renderer = QSvgRenderer(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{content}</svg>'.encode()
    )
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return QIcon(pix)


def theme(name):
    app = QApplication.instance()
    dark = name == "Dark" or (
        name == "System" and app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    )
    bg, panel, fg, muted, line, hover, accent, tint = (
        (
            "#10141e",
            "#191f2c",
            "#f2f5ff",
            "#a9b5cb",
            "#343e51",
            "#262f40",
            "#a4b5ff",
            "#293455",
        )
        if dark
        else (
            "#f4f6fb",
            "#ffffff",
            "#182239",
            "#5a6982",
            "#dbe1ec",
            "#f1f4fb",
            "#354ed7",
            "#ebefff",
        )
    )
    pal = QPalette()
    for role, value in [
        (QPalette.Window, bg),
        (QPalette.WindowText, fg),
        (QPalette.Text, fg),
        (QPalette.Base, panel),
        (QPalette.Button, panel),
        (QPalette.ButtonText, fg),
        (QPalette.Highlight, "#435bef"),
        (QPalette.HighlightedText, "white"),
        (QPalette.PlaceholderText, muted),
    ]:
        pal.setColor(role, QColor(value))
    app.setPalette(pal)
    assets = Path(__file__).with_name("assets").as_posix()
    app.setStyleSheet(f"""
    QWidget {{font: 10pt "Segoe UI"; color:{fg};}}
    QMainWindow,QDialog,QStackedWidget {{background:{bg}}}
    QFrame#card,QFrame#header {{background:{panel};border:1px solid {line};border-radius:13px}}
    QFrame#header {{border-radius:0;border-width:0 0 1px 0}}
    QLabel#brand {{font-size:16pt;font-weight:700}}
    QLabel#title {{font-size:12pt;font-weight:650}}
    QLabel#muted {{color:{muted}}}
    QLabel#hint {{color:{accent};font-weight:600}}
    QPushButton,QComboBox,QSpinBox,QLineEdit,QPlainTextEdit,QListWidget {{border:1px solid {line};background:{panel};border-radius:7px;padding:7px 11px}}
    QPushButton {{font-weight:600; padding:8px 14px}}
    QPushButton#nav,QPushButton#flat {{border:1px solid transparent;color:{muted};background:transparent;padding:8px 11px}}
    QPushButton:hover {{background:{hover}}}
    QPushButton#nav:checked,QPushButton#flat:hover,QPushButton#nav:hover {{background:{tint};color:{accent}}}
    QPushButton#primary {{background:#435bef;color:white;border:1px solid #435bef}}
    QPushButton#primary:hover {{background:#344bd9}}
    QPushButton:disabled,QPushButton#primary:disabled {{background:{hover};color:{muted};border-color:{line}}}
    QLineEdit:focus,QPlainTextEdit:focus,QPushButton:focus,QComboBox:focus {{border:1px solid #778afa}}
    QPlainTextEdit#report {{background:{bg};padding:10px;font:10pt "Cascadia Mono","Consolas"}}
    QCheckBox::indicator:unchecked,QTableWidget::indicator:unchecked {{border:1px solid #8794ab;border-radius:4px;background:{panel}}}
    QComboBox {{padding-right:30px;combobox-popup:0}}
    QComboBox::down-arrow {{image:none;width:0;height:0}}
    QComboBox QAbstractItemView {{background:{panel};border:1px solid {line};outline:none;selection-background-color:{tint};selection-color:{accent}}}
    QSpinBox {{padding-right:22px}}
    QSpinBox::up-button,QSpinBox::down-button {{width:20px;border:none}}
    QSpinBox::up-arrow {{image:url("{assets}/up.svg");width:12px;height:10px}}
    QSpinBox::down-arrow {{image:url("{assets}/down.svg");width:12px;height:10px}}
    QComboBox::drop-down {{width:24px;border:none}}
    QListWidget::item {{padding:8px;border-radius:4px}}
    QListWidget::item:selected {{background:{tint};color:{fg}}}
    QTextBrowser {{padding:8px;border:1px solid {line};border-radius:7px}}
    QCheckBox::indicator:checked,QTableWidget::indicator:checked {{border:1px solid #435bef;border-radius:4px;background:#435bef;image:url("{assets}/check.svg")}}
    QHeaderView::section:horizontal {{padding:6px}}
    QScrollArea {{background:transparent}}
    QTableWidget {{border:none;background:{panel};selection-background-color:{tint};selection-color:{fg};outline:none}}
    QTableWidget::item {{border-bottom:1px solid {line};padding:4px}}
    QHeaderView::section {{background:{bg};color:{muted};border:0;padding:7px;font-weight:600;text-align:left}}
    QCheckBox {{spacing:7px}}
    QCheckBox::indicator,QTableWidget::indicator {{width:16px;height:16px}}
    QSplitter::handle {{background:{bg}}}
    QPushButton#help {{background:{tint};color:{accent};font-weight:700;font-size:12pt;padding:4px 11px}}
    QPushButton#help:hover {{background:{hover}}}
    QPushButton#flat:disabled {{background:transparent;color:{muted};border-color:transparent}}
    QPushButton#nav:focus,QPushButton#primary:focus,QPushButton#flat:focus,QPushButton#help:focus {{border-color:#879bff}}
    QToolTip {{padding:5px;background:{panel};color:{fg};border:1px solid {line}}}
    """)
    return muted, accent, dark
