import subprocess
import sys
from concurrent.futures import CancelledError
from datetime import datetime
from pathlib import Path
from threading import Event

from PySide6.QtCore import (
    QEvent,
    QMimeData,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QDrag, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import VERSION, store, style
from .archive import write_zip
from .changes import MODES, available, changes, snapshot
from .dropdown import Dropdown
from .files import DEFAULTS, Project, unique, walk
from .guidance import COMPARISONS, CONTEXT, HELP, PREFERENCES, STATUS, TIPS
from .optimization import STRATEGIES
from .shell import clipboard_text, reveal


def label(text, kind=""):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(kind)
    return w


class ProjectLabel(QLabel):
    """Keep long paths readable without pushing actions off the right edge."""

    def __init__(self, value="", kind="muted"):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setObjectName(kind)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.setSizePolicy(
            self.sizePolicy().Policy.Ignored, self.sizePolicy().Policy.Preferred
        )
        self.set_value(value)

    def set_value(self, value):
        self.setAccessibleName(value)
        self.setToolTip(value)
        self.setText(self.fontMetrics().elidedText(value, Qt.ElideMiddle, self.width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.set_value(self.accessibleName())


def button(text, slot, kind="", glyph=""):
    w = QPushButton(text)
    w.setObjectName(kind)
    w.clicked.connect(lambda: slot())
    w.setToolTip(TIPS.get(text, ""))
    w.glyph = glyph
    return w


def box(vertical=False, kind="", pad=0, gap=8):
    w = QFrame()
    w.setObjectName(kind)
    layout = (QVBoxLayout if vertical else QHBoxLayout)(w)
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(gap)
    return w


def add(parent, *children):
    for w in children:
        if w is None:
            parent.layout().addStretch()
        elif isinstance(w, tuple):
            parent.layout().addWidget(*w)
        else:
            parent.layout().addWidget(w)
    return parent


def field(hint):
    w = QLineEdit()
    w.setPlaceholderText(hint)
    w.setToolTip(TIPS[hint])
    w.setAccessibleName(hint)
    return w


def combo(items, name):
    w = Dropdown()
    w.addItems(items)
    w.setToolTip(TIPS[name])
    w.setAccessibleName(name)
    return w


def size(n):
    for suffix in ("B", "KB", "MB", "GB"):
        if n < 1000 or suffix == "GB":
            return f"{n:g} {suffix}" if suffix == "B" else f"{n:.1f} {suffix}"
        n /= 1000


def mime(path):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path))])
    return data


def open_path(path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class DragLabel(QLabel):
    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.path.is_file():
            drag = QDrag(self)
            drag.setMimeData(mime(self.path))
            drag.exec(Qt.CopyAction)


class ReportEditor(QPlainTextEdit):
    """Qt normalizes line separators and spaces for display. Keep untouched input."""

    original = None

    def __init__(self):
        super().__init__()
        self.textChanged.connect(self.invalidate)

    def invalidate(self):
        self.original = None

    def setPlainText(self, text):
        super().setPlainText(text)
        self.original = text

    def insertFromMimeData(self, data):
        if data.hasText() and (
            self.document().isEmpty()
            or len(self.textCursor().selectedText())
            == self.document().characterCount() - 1
        ):
            self.setPlainText(clipboard_text(data.text()))
        else:
            super().insertFromMimeData(data)

    def content(self):
        return (
            self.original
            if self.original is not None
            else self.document().toRawText().replace("\u2029", "\n")
        )


def sharing_message(has_report):
    first = (
        "Read AI_REPORT.md first for the original AI report, then inspect"
        if has_report
        else "Inspect"
    )
    return f"Review the attached Contexter package. {first} EXPORT_SUMMARY.md and the included files for context."


def spin(name, value, low, high, suffix):
    control = QSpinBox()
    control.setRange(low, high)
    control.setValue(value)
    control.setSuffix(suffix)
    control.setAccessibleName(name)
    control.setToolTip(TIPS[name])
    control.setKeyboardTracking(False)
    return control


class Job(QThread):
    progress = Signal(int)
    review = Signal(object)

    def __init__(self, fn):
        super().__init__()
        self.cancel = Event()
        self.resume = Event()
        self.fn = fn
        self.error = None

    def run(self):
        try:
            self.result = self.fn()
        except CancelledError:
            self.cancel.set()
        except Exception as exc:
            self.error = str(exc)


class Window(QMainWindow):
    def __init__(self, config=None):
        super().__init__()
        self.setWindowTitle(f"Contexter {VERSION}")
        self.setWindowIcon(style.icon("logo", size=128))
        self.config = (
            config
            or Path(
                QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
            )
            / "settings.json"
        )
        self.data = store.load(self.config)
        self.prefs = self.data.setdefault("preferences", {})
        for key, (_, default, _) in PREFERENCES.items():
            self.prefs.setdefault(key, default)
        self.hints = []
        self.searched = [False, False]
        self.job = None
        self.mode = 0
        self.rows = [[], []]
        self.scanned = None
        self.setAcceptDrops(True)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1120, screen.width() - 24), min(830, screen.height() - 52))
        self.setMinimumSize(
            min(900, screen.width() - 24), min(630, screen.height() - 52)
        )
        self.home = box(True, gap=0)
        self.setCentralWidget(self.home)
        mark = label("")
        mark.setPixmap(style.icon("logo", size=72).pixmap(34, 34))
        self.tabs = [
            button(
                t,
                lambda i=i: self.switch(i),
                "nav",
                ["Report", "Changes", "History", "Settings"][i],
            )
            for i, t in enumerate(
                ["From AI Report", "Recent File Changes", "History", "Settings"]
            )
        ]
        for t in self.tabs:
            t.setCheckable(True)
        self.help_button = button("?", self.show_help, "help")
        self.help_button.setAccessibleName("Help")
        head = box(kind="header", pad=14, gap=5)
        head.layout().setContentsMargins(26, 14, 26, 14)
        add(
            head,
            mark,
            label("Contexter", "brand"),
            None,
            *self.tabs,
            None,
            label("Local only", "muted"),
            self.help_button,
        )
        self.body = box(True, pad=16, gap=9)
        self.header = head
        self.projects = combo([], "Recent projects")
        self.projects.setMinimumWidth(180)
        self.projects.setMaximumWidth(260)
        self.projects.activated.connect(self.activate)
        title = label("Project Folder", "title")
        self.project_hint = self.hint(
            "Select the main folder of the project your AI assistant is working on. "
            "Contexter will search it for referenced files."
        )
        self.project_hint.setWordWrap(True)
        self.root = ProjectLabel()
        self.choose_button = button("Choose folder", self.choose, "", "folder")
        examples = (
            "If your AI is building a website, select the website's main project folder.\n"
            "If your AI is working on a game, select the game's project folder.\n"
            "Do not select the AI assistant's installation folder or Contexter's folder "
            "unless that is the actual project you are working on.\n\n"
            "Use the dropdown to switch between previously used projects."
        )
        for control in (title, self.choose_button, self.project_hint):
            control.setToolTip(examples)
        self.choose_button.setAccessibleDescription(examples)
        bar = add(
            box(True, gap=2),
            add(box(), title, self.projects, (self.root, 1), self.choose_button),
            self.project_hint,
        )
        self.intro = add(
            box(kind="card", pad=6),
            label("Quick start", "hint"),
            label(
                "1  Select your project folder     2  Paste your AI report     3  Find and review your files     4  Export your ZIP"
            ),
            None,
            button("Skip", self.dismiss_intro, "flat"),
        )
        self.intro.setVisible(self.prefs["guidance"] and not self.data.get("guided"))
        self.stack = QStackedWidget()
        self.workspace = box(True, gap=10)
        self.inputs = QStackedWidget()
        self.inputs.addWidget(self.report_panel())
        self.inputs.addWidget(self.changes_panel())
        split = QSplitter(Qt.Vertical)
        split.setHandleWidth(12)
        split.setChildrenCollapsible(False)
        split.addWidget(self.inputs)
        split.addWidget(self.results_panel())
        split.setSizes([205, 365])
        self.message = label("Files stay on this device until you share them.", "muted")
        self.message.setWordWrap(True)
        self.message.setMinimumWidth(335)
        self.last = button("Last ZIP", self.last_menu, "flat", "zip")
        self.create = button("Create ZIP", lambda: self.export(False), "", "zip")
        self.pack = button("Pack && Copy", lambda: self.export(True), "primary", "copy")
        self.summary = label("", "title")
        self.export_hint = self.hint("One ZIP for your chat.")
        self.pack.setAccessibleName("Pack and Copy")
        footer = add(
            box(),
            add(
                box(True, gap=1),
                add(box(), self.summary, self.export_hint),
                self.message,
            ),
            None,
            self.last,
            self.create,
            self.pack,
        )
        self.success = self.success_panel()
        add(self.workspace, self.intro, (split, 1))
        self.workspace_scroll = QScrollArea()
        self.workspace_scroll.setFrameShape(QFrame.NoFrame)
        self.workspace_scroll.setWidgetResizable(True)
        self.workspace_scroll.setWidget(self.workspace)
        self.stack.addWidget(
            add(box(True, gap=5), (self.workspace_scroll, 1), self.success, footer)
        )
        self.stack.addWidget(self.history_panel())
        self.stack.addWidget(self.settings_panel())
        add(self.body, bar, (self.stack, 1))
        add(self.home, head, (self.body, 1))
        for key, fn in [
            ("F1", self.show_help),
            ("Ctrl+Return", self.scan),
            ("Ctrl+Shift+C", lambda: self.export(True)),
            ("Ctrl+O", self.choose),
            ("Ctrl+F", self.search.setFocus),
            ("Ctrl+E", lambda: self.export(False)),
            ("Ctrl+Shift+V", self.paste),
        ]:
            QShortcut(key, self, activated=fn)
        self.help_dialog = None
        self.tip_timer = QTimer(self, singleShot=True, interval=650)
        self.tip_timer.timeout.connect(self.keyboard_tip)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.apply_theme()
        QApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)
        self.refresh_projects()
        self.switch(0)
        if self.item:
            self.report.setFocus()
        else:
            self.choose_button.setFocus()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().height() < 720
        margin = 7 if compact else 16
        self.header.layout().setContentsMargins(20, margin, 20, margin)
        self.body.layout().setContentsMargins(margin, margin, margin, margin)
        self.workspace.layout().setSpacing(5 if compact else 10)
        for panel in [
            self.inputs.widget(0),
            self.inputs.widget(1),
            self.list_stack.parentWidget(),
        ]:
            panel.layout().setContentsMargins(margin, margin, margin, margin)
            panel.layout().setSpacing(4 if compact else 8)

    def hint(self, text):
        w = label(text, "muted")
        self.hints.append(w)
        w.setVisible(self.prefs["explanations"])
        return w

    def eventFilter(self, obj, event):
        kind = event.type()
        if (
            kind in (QEvent.ToolTip, QEvent.FocusIn, QEvent.FocusOut, QEvent.KeyPress)
            and isinstance(obj, QWidget)
            and (obj.window() == self or self.isAncestorOf(obj))
        ):
            if kind == QEvent.ToolTip:
                return not self.prefs["tooltips"]
            self.tip_timer.stop()
            QToolTip.hideText()
            if kind == QEvent.FocusIn and event.reason() in (
                Qt.TabFocusReason,
                Qt.BacktabFocusReason,
            ):
                self.tip_timer.start()
        return False

    def keyboard_tip(self):
        w = QApplication.focusWidget()
        if w and self.prefs["tooltips"] and self.isAncestorOf(w):
            tip = w.toolTip()
            if w == self.table and w.currentItem():
                tip = self.table.item(w.currentRow(), 4).toolTip()
            if tip:
                QToolTip.showText(w.mapToGlobal(w.rect().bottomLeft()), tip, w)

    def dismiss_intro(self):
        self.intro.hide()
        self.data["guided"] = True
        self.persist()

    def quick_start(self):
        self.help_dialog.hide()
        self.switch(0)
        self.intro.show()

    def show_help(self):
        if not self.help_dialog:
            d = self.help_dialog = QDialog(self)
            d.setWindowTitle("Contexter Help")
            d.resize(555, min(660, self.height()))
            self.help_text = QTextBrowser()
            self.help_text.setAccessibleName("Offline help")
            layout = QVBoxLayout(d)
            layout.addWidget(
                add(
                    box(),
                    label("Help", "title"),
                    None,
                    button("Quick start", self.quick_start),
                    button("Close", d.close),
                )
            )
            layout.addWidget(self.help_text)
        self.update_help()
        self.help_dialog.show()
        self.help_dialog.raise_()
        self.help_text.setFocus()

    def update_help(self):
        if self.help_dialog:
            context = CONTEXT[next(i for i, t in enumerate(self.tabs) if t.isChecked())]
            self.help_text.setHtml(
                f"<p><b>{context}</b></p>"
                + "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in HELP)
            )

    def report_panel(self):
        self.report = ReportEditor()
        self.report.setObjectName("report")
        self.report.setAccessibleName("AI Report")
        self.report.setToolTip(
            TIPS["AI Report"]
            + " Edit or redact this text before exporting AI_REPORT.md."
        )
        self.report.setTabChangesFocus(True)
        self.report.setMinimumHeight(self.report.fontMetrics().lineSpacing() * 3 + 24)
        self.report.setAcceptDrops(False)
        self.report.setPlaceholderText(
            "Paste your assistant’s message here. Try a path like src/main.py."
        )
        self.report.textChanged.connect(self.edited)
        self.include = QCheckBox(
            "Include AI_REPORT.md · review paths, credentials and private text"
        )
        self.include.setChecked(self.prefs["include_report"])
        self.include.toggled.connect(
            lambda on: self.options["include_report"].setChecked(on)
        )
        self.include.setToolTip(
            "Includes the full report above, including private paths and text."
        )
        head = add(
            box(),
            label("AI Report", "title"),
            self.hint(
                "Paste your assistant’s final message to find the files it mentions."
            ),
            None,
            button("Clear", self.report.clear, "flat"),
            button("Paste", self.paste, "flat", "paste"),
        )
        foot = add(
            box(),
            self.include,
            None,
            label("Ctrl + Enter", "muted"),
            button("Find Files", self.scan, "primary", "scan"),
        )
        return add(box(True, "card", 15), head, (self.report, 1), foot)

    def changes_panel(self):
        self.source = combo([name for name, _ in COMPARISONS], "Comparison")
        for i, (_, tip) in enumerate(COMPARISONS):
            self.source.setItemData(i, tip, Qt.ToolTipRole)
        self.commit = field("Commit hash")
        self.commit.hide()
        self.commit.textEdited.connect(self.change_source)
        self.source.currentIndexChanged.connect(self.change_source)
        self.checkpoint = label("", "muted")
        self.note = self.hint(COMPARISONS[0][1])
        self.note.setWordWrap(True)
        return add(
            box(True, "card", 16),
            add(
                box(),
                label("File changes", "title"),
                label("Exports use current files on disk.", "muted"),
                None,
                self.checkpoint,
                button("Save checkpoint", self.checkpoint_save),
            ),
            self.note,
            None,
            add(
                box(),
                self.source,
                self.commit,
                None,
                button("Find changes", self.scan, "primary", "scan"),
            ),
        )

    def results_panel(self):
        self.count = label("Files", "title")
        self.search = field("Search files…")
        self.search.setMaximumWidth(195)
        self.filter = combo(
            ["All statuses", *[name for name, _ in STATUS.values()], "Selected"],
            "Filter by status",
        )
        for i, (_, tip) in enumerate(STATUS.values(), 1):
            self.filter.setItemData(i, tip, Qt.ToolTipRole)
        self.filter.setItemData(
            0, "Show every status matching your search.", Qt.ToolTipRole
        )
        self.filter.setItemData(
            self.filter.count() - 1,
            "Review checked files before exporting.",
            Qt.ToolTipRole,
        )
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_rows)
        self.filter.currentIndexChanged.connect(self.filter_rows)
        head = add(
            box(),
            self.count,
            self.hint("Review checked files before sharing."),
            None,
            self.search,
            self.filter,
            button("Add files", self.manual, "", "plus"),
        )
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["", "Name", "Path", "Size", "Status", "Detected by"]
        )
        self.table.setAccessibleName("Detected files")
        self.table.setShowGrid(False)
        self.table.setToolTip("Check files to export. Double-click a row to review it.")
        self.table.setTabKeyNavigation(False)
        QShortcut(
            "Space",
            self.table,
            activated=self.toggle_current,
            context=Qt.WidgetShortcut,
        )
        for i, tip in enumerate(
            [
                "Check to include this file in the ZIP.",
                "Double-click to review the file.",
                "Location in your project or full external path.",
                "Size before ZIP compression.",
                "Why this row can or cannot be exported.",
                "How Contexter found this item.",
            ]
        ):
            self.table.horizontalHeaderItem(i).setToolTip(tip)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(36)
        h = self.table.horizontalHeader()
        h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for i, width in enumerate([38, 155, 200, 80, 148, 147]):
            self.table.setColumnWidth(i, width)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemChanged.connect(self.toggled)
        self.table.cellDoubleClicked.connect(lambda *_: self.action())
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.context)
        self.table.setAcceptDrops(False)
        QShortcut(
            "Return", self.table, activated=self.action, context=Qt.WidgetShortcut
        )
        QShortcut(
            "Delete", self.table, activated=self.remove, context=Qt.WidgetShortcut
        )
        self.placeholder = add(
            box(True, gap=4),
            None,
            label("No files yet", "title"),
            label("Scan a report or drop files here to review them.", "muted"),
            None,
        )
        for l in self.placeholder.findChildren(QLabel):
            l.setAlignment(Qt.AlignCenter)
        self.list_stack = QStackedWidget()
        self.list_stack.addWidget(self.placeholder)
        self.list_stack.addWidget(self.table)
        self.review = button("Review", self.action, "flat")
        self.table.currentCellChanged.connect(self.action_label)
        self.table.currentCellChanged.connect(self.status_tip)
        self.select_all = button("Select all", lambda: self.select(True), "flat")
        self.deselect = button("Deselect all", lambda: self.select(False), "flat")
        self.locate = button("Location", self.location, "flat", "folder")
        self.remove_row = button("Remove", self.remove, "flat")
        foot = add(
            box(),
            self.select_all,
            self.deselect,
            None,
            self.review,
            self.locate,
            self.remove_row,
        )
        return add(box(True, "card", 15), head, (self.list_stack, 1), foot)

    def history_panel(self):
        self.history = QListWidget()
        self.history.setAccessibleName("Export history")
        self.history.setToolTip(TIPS["Export history"])
        self.history_empty = label(
            "No exports yet. Create a ZIP from a report or recent changes to see it here.",
            "muted",
        )
        self.history_empty.setAlignment(Qt.AlignCenter)
        self.history_buttons = [
            button("Clear history", self.clear_history),
            button("Open folder", self.history_open),
            button("Copy ZIP", lambda: self.history_open(True), "primary", "copy"),
        ]
        self.history.itemDoubleClicked.connect(lambda *_: self.history_open())
        return add(
            box(True, "card", 20),
            add(
                box(),
                label("Export history", "title"),
                None,
                self.history_buttons[0],
            ),
            label(
                "Stored on this device. Clearing this list keeps your ZIP files.",
                "muted",
            ),
            self.history,
            (self.history_empty, 1),
            add(
                box(),
                None,
                *self.history_buttons[1:],
            ),
        )

    def settings_panel(self):
        self.theme = combo(["System", "Light", "Dark"], "Appearance")
        self.theme.setCurrentText(self.data["theme"])
        self.theme.currentTextChanged.connect(self.apply_theme)
        self.name = field("Project name")
        self.output = field("Export folder")
        self.rules = QPlainTextEdit()
        self.rules.setAccessibleName("Exclusion patterns")
        self.rules.setToolTip(TIPS["Exclusion patterns"])
        self.rules.setTabChangesFocus(True)
        self.rules.setMinimumHeight(95)
        self.options = {}
        groups = box(gap=24)
        for i, (key, (title, _, tip)) in enumerate(PREFERENCES.items()):
            if key in ("open_folder", "tooltips"):
                group = add(
                    box(True),
                    label(
                        "Export behavior" if not i else "Help & accessibility", "title"
                    ),
                )
                group.layout().setAlignment(Qt.AlignTop)
                add(groups, (group, 1))
            cb = self.options[key] = QCheckBox(title)
            cb.setToolTip(tip)
            cb.setChecked(self.prefs[key])
            cb.toggled.connect(lambda on, k=key: self.preference(k, on))
            if key not in ("smart", "automatic"):
                add(group, cb)
        self.limit = spin(
            "Maximum ZIP Size", self.data.get("limit_mb", 500), 1, 1000000, " MB"
        )
        self.margin = spin("Safety margin", self.data.get("margin", 1), 0, 25, " %")
        self.strategy = combo(STRATEGIES, "Size optimization strategy")
        self.strategy.setCurrentText(self.data.get("strategy", STRATEGIES[0]))
        presets = combo(
            ["Presets", "20 MB", "100 MB", "250 MB", "500 MB", "1 GB"],
            "Maximum ZIP Size",
        )

        def preset(index):
            if index:
                self.limit.setValue([0, 20, 100, 250, 500, 1000][index])
                presets.setCurrentIndex(0)

        presets.activated.connect(preset)

        def save(key, value):
            self.data[key] = value
            self.persist()

        self.limit.valueChanged.connect(lambda value: save("limit_mb", value))
        self.margin.valueChanged.connect(lambda value: save("margin", value))
        self.strategy.currentTextChanged.connect(lambda value: save("strategy", value))
        messages = add(box(True), label("Sharing message", "title"))
        self.messages = {}
        for flag, title in [(True, "With report"), (False, "Without report")]:
            key = "message_report" if flag else "message_plain"
            edit = self.messages[flag] = QLineEdit(self.data.get(key, ""))
            edit.setAccessibleName(title)
            edit.setPlaceholderText("Use default message · hover to preview")
            edit.setToolTip(
                "Leave blank for the default message. " + sharing_message(flag)
            )
            edit.textChanged.connect(lambda text, k=key: save(k, text))
            caption = label(title)
            caption.setMinimumWidth(
                caption.fontMetrics().horizontalAdvance("Without report") + 8
            )
            add(messages, add(box(), caption, (edit, 1)))
        controls = add(
            box(True),
            self.options["automatic"],
            add(
                box(),
                label("Maximum ZIP Size"),
                self.limit,
                presets,
                None,
                label("Safety margin"),
                self.margin,
            ),
            add(
                box(),
                label("Size optimization strategy"),
                self.strategy,
                None,
                label("1 MB = 1,000,000 bytes", "muted"),
            ),
        )
        controls.setEnabled(self.prefs["smart"])
        self.options["smart"].toggled.connect(controls.setEnabled)
        management = add(
            box(True),
            label("Size Management", "title"),
            self.options["smart"],
            controls,
            label(
                "Review proposed omissions before export. Excluded files stay on disk but the recipient loses that context.",
                "muted",
            ),
        )
        self.project_options = add(
            box(True),
            label("Project name", "title"),
            self.name,
            label("Export folder", "title"),
            add(
                box(),
                (self.output, 1),
                button("Browse", self.browse_output, "", "folder"),
            ),
            add(
                box(),
                label("Exclusions", "title"),
                None,
                button(
                    "Restore defaults",
                    lambda: self.rules.setPlainText(DEFAULTS),
                    "flat",
                ),
            ),
            label(
                "One file name or pattern per line (e.g. *.log). Removing rules may expose secrets.",
                "muted",
            ),
            (self.rules, 1),
            add(
                box(),
                label(f"Contexter {VERSION}   ·   Local storage only", "muted"),
                None,
                button("Save project settings", self.settings_save, "primary"),
            ),
        )

        self.saved_projects = box(True, gap=4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(
            add(
                box(True, "card", 16, 12),
                add(
                    box(),
                    label("Appearance", "title"),
                    label("Theme and preferences save automatically.", "muted"),
                    None,
                    self.theme,
                ),
                groups,
                messages,
                management,
                label("Manage Projects", "title"),
                self.saved_projects,
                (self.project_options, 1),
            )
        )
        return scroll

    def preference(self, key, on):
        self.prefs[key] = on
        if key == "include_report":
            self.include.setChecked(on)
        elif key == "explanations":
            for w in self.hints:
                w.setVisible(on)
        elif key == "guidance":
            self.intro.setVisible(on and not self.data.get("guided"))
        elif key == "confirmation" and not on:
            self.success.hide()
        elif key == "tooltips" and not on:
            QToolTip.hideText()
        self.persist()

    def apply_theme(self):
        self.data["theme"] = self.theme.currentText()
        muted, self.accent, self.dark = style.theme(self.data["theme"])
        for b in self.findChildren(QPushButton):
            if getattr(b, "glyph", ""):
                b.setIcon(
                    style.icon(
                        b.glyph, "white" if b.objectName() == "primary" else muted
                    )
                )
                b.setIconSize(QSize(17, 17))
        if hasattr(self, "item"):
            self.persist()
            self.render()

    def persist(self):
        try:
            store.save(self.config, self.data)
        except OSError as exc:
            self.error(exc)

    def error(self, err):
        dialog = QMessageBox(QMessageBox.Warning, "Contexter", "", parent=self)
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(
            "Could not access a file or save settings. Check the location and permissions.\n\n"
            + str(err)
            if isinstance(err, OSError)
            else str(err)
        )
        dialog.exec()

    def run(self, text, fn, done, packing=False):
        if self.job:
            return
        self.success.hide()
        self.message.setText(text)
        self.home.setEnabled(False)
        self.job = Job(fn)
        if packing:
            self.progress = QProgressDialog(
                "Compressing selected files…", "Cancel", 0, 100, self
            )
            self.progress.setWindowTitle("Create ZIP")
            self.progress.setMinimumWidth(390)
            self.progress.setMinimumDuration(500)
            self.progress.setAutoClose(False)
            self.progress.setAutoReset(False)
            self.progress.setValue(0)
            self.progress.canceled.connect(self.job.cancel.set)
            self.job.progress.connect(self.update_progress)
            self.job.review.connect(self.review_size)

        def finish():
            job = self.job
            self.job = None
            self.home.setEnabled(True)
            if packing:
                self.progress.reset()
                self.progress.deleteLater()
            if job.error is not None:
                self.message.setText(
                    "Could not finish. Check the folder and try again."
                )
                self.error(
                    (
                        "ZIP could not be verified. Check your selection and export folder, then try again."
                        if text.startswith("Packing")
                        else "Could not finish. Check your project folder and selection, then try again."
                    )
                    + "\n\n"
                    + job.error
                )
            else:
                if job.cancel.is_set() and not hasattr(job, "result"):
                    self.message.setText("Export cancelled · no ZIP created.")
                else:
                    done(job.result)

        self.job.finished.connect(finish)
        self.job.start()

    def showEvent(self, event):
        super().showEvent(event)
        QApplication.instance().installEventFilter(self)

    def closeEvent(self, event):
        if self.job:
            event.ignore()
        else:
            QApplication.instance().removeEventFilter(self)
            super().closeEvent(event)

    def remove_project(self, project):
        if self.job:
            return
        dialog = QMessageBox(QMessageBox.Question, "Manage Projects", "", parent=self)
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(f"Remove {project['name']} from Contexter?")
        dialog.setInformativeText(
            "This only removes the saved project from Contexter. "
            "Your original files and folders will not be deleted."
        )
        cancel = dialog.addButton(QMessageBox.Cancel)
        remove = dialog.addButton("Remove project", QMessageBox.DestructiveRole)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        if dialog.clickedButton() != remove:
            return

        remaining = [p for p in self.data["projects"] if p is not project]
        try:
            store.save(self.config, dict(self.data, projects=remaining))
        except OSError as exc:
            self.error(exc)
            return
        self.data["projects"] = remaining
        if project is self.item:
            self.refresh_projects()
            if self.mode and self.item:
                self.detect_git()
        else:
            self.project_list()

    def project_list(self):
        layout = self.saved_projects.layout()
        while layout.count():
            row = layout.takeAt(0).widget()
            row.hide()
            row.deleteLater()
        self.projects.clear()
        for p in self.data["projects"]:
            self.projects.addItem(p["name"])
            self.projects.setItemData(
                self.projects.count() - 1, p["root"], Qt.ToolTipRole
            )
            remove = button(
                "Remove project",
                lambda project=p: self.remove_project(project),
                "flat",
                "remove",
            )
            remove.setAccessibleName(f"Remove project {p['name']}")
            remove.setToolTip(p["root"])
            remove.setIcon(style.icon("remove", self.accent))
            details = box(True, gap=0)
            for value, kind in [(p["name"], "hint"), (p["root"], "muted")]:
                add(details, ProjectLabel(value, kind))
            add(self.saved_projects, add(box(), (details, 1), remove))
        if not self.data["projects"]:
            add(
                self.saved_projects,
                label("No saved projects. Use Choose folder to add one.", "muted"),
            )

    def refresh_projects(self):
        self.project_list()
        self.item = self.data["projects"][0] if self.data["projects"] else None
        self.inputs.widget(1).setEnabled(bool(self.item))
        self.project_options.setEnabled(bool(self.item))
        self.projects.setVisible(bool(self.item))
        p = self.item
        self.root.set_value(
            p["root"] if p else "No project selected. Click Choose folder to start."
        )
        self.name.setText(p["name"] if p else "")
        self.output.setText(p["output"] if p else "")
        self.rules.setPlainText(p["rules"] if p else "")
        self.checkpoint.setText(
            "Checkpoint  " + p["checkpoint"]["date"]
            if p and p["checkpoint"]
            else "No checkpoint"
        )
        if p:
            self.message.setText(
                "Choose a comparison to find edits."
                if self.mode
                else "Paste a report or add files."
            )
        else:
            self.message.setText("Choose a project folder to start.")
        self.reset_filters()
        self.rows = [[], []]
        self.searched = [False, False]
        self.success.hide()
        self.scanned = None
        self.render()

    def activate(self, i):
        if not self.item:
            self.choose()
            return
        self.set_project(self.data["projects"][i]["root"])

    def set_project(self, root):
        try:
            store.recent(self.data, walk(Path(root)))
        except (ValueError, OSError) as exc:
            self.projects.setCurrentIndex(0)
            self.error("Choose an accessible local project folder.\n\n" + str(exc))
            return
        self.persist()
        self.refresh_projects()
        if self.mode == 1:
            self.detect_git()

    def choose(self):
        if self.job:
            return
        path = QFileDialog.getExistingDirectory(self, "Choose project folder")
        if path:
            self.set_project(path)

    def ready(self):
        if not self.item:
            self.choose()
        return bool(self.item)

    def project(self):
        return Project(self.item["root"], self.item["rules"])

    def browse_output(self):
        path = QFileDialog.getExistingDirectory(self, "Export folder")
        if path:
            self.output.setText(path)

    def settings_save(self):
        if not self.ready():
            return
        name = self.name.text().strip()
        if (
            not name
            or any(c in name for c in '<>:"/\\|?*')
            or not Path(self.output.text()).is_absolute()
        ):
            self.error(
                "Use a name without special characters and choose a full export folder path with Browse."
            )
            return
        self.item.update(
            name=name, output=self.output.text(), rules=self.rules.toPlainText()
        )
        self.persist()
        self.refresh_projects()
        self.switch(0)
        self.message.setText("Project saved · click Find Files to apply the rules.")

    def switch(self, i):
        for j, t in enumerate(self.tabs):
            t.setChecked(j == i)
        self.stack.setCurrentIndex(max(0, i - 1))
        self.update_help()
        self.success.hide()
        if i < 2:
            self.mode = i
            self.inputs.setCurrentIndex(i)
            if self.item:
                self.message.setText(
                    "Review checked files before exporting."
                    if self.entries
                    else "Choose a comparison."
                    if i
                    else "Paste a report or add files."
                )
            self.reset_filters()
            self.render()
            if i == 1 and self.item:
                self.detect_git()
        if i == 2:
            self.history.clear()
            for h in self.data["history"]:
                self.history.addItem(h["date"] + "     " + h["path"])
                self.history.item(self.history.count() - 1).setToolTip(h["path"])
            self.history_state()
            if self.history.count():
                self.history.setCurrentRow(0)

    def detect_git(self):
        def update(ok):
            for i in range(6):
                self.source.model().item(i).setEnabled(ok)
            if not ok:
                self.source.setCurrentIndex(6 if self.item["checkpoint"] else 7)
            elif self.source.currentIndex() >= 6 and not self.rows[1]:
                self.source.setCurrentIndex(0)
            self.change_source(clear=False)
            self.message.setText(
                "Git available" if ok else "No Git repository · local comparisons only"
            )

        self.run("Checking Git…", lambda: available(self.item["root"]), update)

    def change_source(self, *_, clear=True):
        i = self.source.currentIndex()
        self.commit.setVisible(i == 5)
        self.note.setText(COMPARISONS[i][1])
        self.success.hide()
        if clear:
            self.searched[1] = False
            self.rows[1] = []
            self.render()

    def checkpoint_save(self):
        if not self.ready():
            return
        if (
            self.item["checkpoint"]
            and QMessageBox.question(
                self,
                "Replace checkpoint",
                "Replace this project’s previous checkpoint?",
            )
            != QMessageBox.Yes
        ):
            return

        def done(cp):
            self.item["checkpoint"] = cp
            self.persist()
            self.checkpoint.setText("Checkpoint  " + cp["date"])
            self.message.setText("Local checkpoint saved")
            self.source.setCurrentIndex(6)
            self.change_source()

        self.run("Recording metadata…", lambda: snapshot(self.project()), done)

    def paste(self):
        if not self.job:
            self.switch(0)
            text = clipboard_text(QApplication.clipboard().text())
            if not text.strip():
                self.message.setText("Copy report text first, then click Paste.")
                return
            self.report.setPlainText(text)
            self.report.setFocus()

    def edited(self):
        self.success.hide()
        if self.mode == 0 and self.scanned is not None:
            self.searched[0] = False
            self.rows[0] = []
            self.scanned = None
            self.render()
            self.message.setText("Report changed · click Find Files again.")

    def scan(self):
        if self.job or self.stack.currentIndex() != 0:
            return
        if not self.item and self.mode:
            self.choose()
            return
        if not self.ready():
            return
        report = self.report.toPlainText()
        i = self.source.currentIndex()
        commit = self.commit.text().strip()
        cp = self.item["checkpoint"]
        mode = self.mode

        def done(rows):
            self.searched[mode] = True
            self.rows[mode] = rows
            if mode == 0:
                self.scanned = report
            self.reset_filters()
            self.render()
            self.message.setText(
                "Double-click a row to review"
                if rows
                else "Try another comparison or add files."
                if mode
                else "Check your project folder and report."
            )

        self.run(
            "Scanning…",
            lambda: (
                changes(self.project(), i, cp, commit)
                if mode
                else self.project().scan(report)
            ),
            done,
        )

    @property
    def entries(self):
        return self.rows[self.mode]

    def archive_key(self, e):
        root = Path(self.item["root"])
        return (
            e.path.relative_to(root).as_posix()
            if e.path.is_relative_to(root)
            else "external/" + e.path.name
        )

    def render(self):
        t = self.table
        t.blockSignals(True)
        t.clearContents()
        t.setRowCount(len(self.entries))
        colors = {
            "Found": ("#13785e", "#62dcc0"),
            "Missing": ("#b13842", "#ff8999"),
            "Excluded": ("#69758a", "#bac1d1"),
            "Ambiguous": ("#ab650c", "#fbc175"),
            "Deleted": ("#b13842", "#ff8999"),
        }
        for i, e in enumerate(self.entries):
            rel = (
                e.path.relative_to(self.item["root"])
                if e.path.is_relative_to(self.item["root"])
                else e.path
            )
            for j, text in enumerate(
                [
                    "",
                    e.path.name,
                    str(rel),
                    size(e.size) if self.eligible(e) else "—",
                    "Folder" if e.folder else STATUS[e.status][0],
                    "Protected"
                    if self.archive_key(e) in self.item.get("pinned", [])
                    else "New to Git"
                    if e.reason == "Untracked"
                    else e.reason,
                ]
            ):
                cell = QTableWidgetItem(text)
                tip = TIPS["Expand"] if e.folder else STATUS[e.status][1]
                cell.setToolTip(
                    str(e.path)
                    if j in (1, 2)
                    else tip
                    if j in (0, 4)
                    else "File size before compression"
                    if j == 3
                    else "How this item was identified · " + text
                )
                if j == 4:
                    cell.setData(Qt.AccessibleDescriptionRole, tip)
                if j == 0 and self.eligible(e):
                    cell.setCheckState(Qt.Checked if e.selected else Qt.Unchecked)
                if j == 4:
                    cell.setForeground(
                        QColor(
                            colors.get(e.status, (self.accent, self.accent))[self.dark]
                        )
                    )
                if j in (1, 4):
                    font = cell.font()
                    font.setWeight(font.Weight.DemiBold)
                    cell.setFont(font)
                t.setItem(i, j, cell)
        t.blockSignals(False)

        self.count.setText(f"Files  ·  {len(self.entries)}")
        self.filter_rows()
        if self.entries:
            t.setCurrentCell(0, 1)
        self.action_label()
        self.total()

    def eligible(self, e):
        return e.status in ("Found", "New", "Modified") and not e.folder

    def total(self):
        chosen = [e for e in self.entries if e.selected]
        self.summary.setText(
            f"{len(chosen)} selected   ·   {size(sum(e.size for e in chosen))}"
        )
        self.create.setEnabled(bool(chosen))
        self.pack.setEnabled(bool(chosen))
        self.last.setVisible(bool(self.data["history"]))

    def reset_filters(self):
        self.search.clear()
        self.filter.setCurrentIndex(0)

    def filter_rows(self):
        term = self.search.text().casefold()
        state = self.filter.currentText()
        visible = 0
        for i, e in enumerate(self.entries):
            ok = term in str(e.path).casefold() and (
                state in ("All statuses", STATUS[e.status][0])
                or state == "Selected"
                and e.selected
            )
            self.table.setRowHidden(i, not ok)
            visible += int(ok)
        self.list_stack.setCurrentIndex(int(bool(visible)))
        if not visible:
            title, detail = self.placeholder.findChildren(QLabel)
            if self.entries:
                title.setText("No files match these filters")
                detail.setText(
                    "Clear the search and choose All statuses. Hidden checked files still export."
                )
            elif not self.item:
                title.setText("Start with your project folder")
                detail.setText(
                    "Use Choose folder above or drop your project folder here."
                )
            elif self.mode:
                title.setText(
                    "No changes found" if self.searched[1] else "Find recent edits"
                )
                detail.setText(
                    "Choose another comparison or add files manually."
                    if self.searched[1]
                    else "Choose a comparison and click Find changes, or drop files here."
                )
            else:
                title.setText(
                    "No file references found" if self.searched[0] else "No files yet"
                )
                detail.setText(
                    "Check the project folder and file names in your report, or use Add files."
                    if self.searched[0]
                    else "Paste your report and click Find Files, or drop files here."
                )
        self.action_label()

    def toggle_current(self):
        if (e := self.current()) and self.eligible(e):
            self.table.item(self.table.currentRow(), 0).setCheckState(
                Qt.Unchecked if e.selected else Qt.Checked
            )

    def toggled(self, item):
        if item.column() == 0:
            e = self.entries[item.row()]
            e.selected = self.eligible(e) and item.checkState() == Qt.Checked
            self.total()
            self.filter_rows()

    def select(self, on):
        for i, e in enumerate(self.entries):
            if self.eligible(e) and not self.table.isRowHidden(i):
                e.selected = on
        self.render()

    def current(self):
        i = self.table.currentRow()
        return (
            self.entries[i]
            if 0 <= i < len(self.entries) and not self.table.isRowHidden(i)
            else None
        )

    def status_tip(self, *_):
        if self.table.hasFocus() and self.prefs["tooltips"]:
            self.tip_timer.start()

    def action_label(self, *_):
        e = self.current()
        self.review.setText(
            "Review"
            if not e
            else "Expand"
            if e.folder
            else "Preview"
            if self.eligible(e)
            else "Resolve"
            if e.status in ("Missing", "Ambiguous")
            else "Details"
        )

        self.review.setToolTip(TIPS[self.review.text()])
        self.review.setEnabled(bool(e))
        self.remove_row.setEnabled(bool(e))
        self.locate.setEnabled(bool(e and self.eligible(e)))
        selectable = any(
            self.eligible(row) and not self.table.isRowHidden(i)
            for i, row in enumerate(self.entries)
        )
        self.select_all.setEnabled(selectable)
        self.deselect.setEnabled(selectable)

    def remove(self):
        if e := self.current():
            self.entries.remove(e)
            self.render()

    def location(self):
        if (e := self.current()) and self.eligible(e):
            if sys.platform == "win32":
                subprocess.Popen(["explorer.exe", "/select,", str(e.path)])
            else:
                open_path(e.path.parent)

    def context(self, pos):
        self.table.setCurrentCell(self.table.rowAt(pos.y()), 1)
        if not (e := self.current()):
            return
        menu = QMenu(self)
        menu.addAction(self.review.text(), self.action)
        if self.eligible(e):
            key = self.archive_key(e)
            pins = set(self.item.get("pinned", []))

            def toggle():
                self.item["pinned"] = sorted(pins ^ {key})
                self.persist()
                self.render()

            menu.addAction(
                "Remove protection" if key in pins else "Always Include", toggle
            )
            menu.addAction("Open file", self.open_file)
            menu.addAction("Open file location", self.location)
        menu.addAction("Remove", self.remove)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def open_file(self):
        if (e := self.current()) and self.eligible(e):
            if e.path.suffix.lower() not in {
                ".txt",
                ".md",
                ".csv",
                ".json",
                ".log",
                ".xml",
                ".toml",
                ".yaml",
                ".yml",
                ".rst",
                ".ini",
                ".py",
                ".js",
                ".ts",
                ".css",
                ".html",
                ".lua",
                ".luau",
            }:
                self.action()
            elif sys.platform == "win32":
                subprocess.Popen(["notepad.exe", str(e.path)])
            else:
                self.action()

    def action(self):
        if not (e := self.current()):
            return
        if e.folder:

            def expand():
                p = self.project()
                if not p.inspect(e.path).folder:
                    raise ValueError("Folder is no longer available.")
                rows = [p.inspect(f, "Folder") for f in p.paths(e.path)]
                for r in rows:
                    r.selected = False
                return rows

            self.run("Reading folder…", expand, lambda rows: self.merge(rows, e))
        elif e.choices:
            options = [str(p.relative_to(self.item["root"])) for p in e.choices]
            dialog = QDialog(self)
            dialog.setWindowTitle("Resolve match")
            layout = QVBoxLayout(dialog)
            layout.addWidget(label("Choose a project file"))
            choice = Dropdown()
            choice.setAccessibleName("Choose a project file")
            choice.setMaximumWidth(int(self.screen().availableGeometry().width() * 0.8))
            choice.addItems(options)
            for i, path in enumerate(options):
                choice.setItemData(i, path, Qt.ToolTipRole)
            layout.addWidget(choice)
            buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            if dialog.exec():
                self.add_paths([e.choices[choice.currentIndex()]], e)
        elif e.status == "Missing":
            self.manual(e)
        elif e.reason == "Outside project · review":
            if (
                QMessageBox.question(
                    self,
                    "Outside project",
                    f"Include this external file?\n{e.path}\nIt will be stored under external/.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                == QMessageBox.Yes
            ):
                row = self.project().inspect(e.path, "Authorized external", allow=True)
                if row.folder:
                    self.error("Add external files individually.")
                else:
                    self.merge([row], e)
        elif self.eligible(e):

            def read():
                if not self.project().inspect(e.path, allow=e.external).selected:
                    raise ValueError("File unavailable. Scan again.")
                with e.path.open("rb") as stream:
                    chunk = stream.read(65536)
                return (
                    "Binary file · preview unavailable"
                    if b"\0" in chunk
                    else chunk.decode("utf8", "replace")
                )

            def preview(text):
                d = QDialog(self)
                d.resize(710, 490)
                d.setWindowTitle(e.path.name + " · Preview")
                view = QPlainTextEdit()
                view.setReadOnly(True)
                view.setPlainText(text)
                layout = QVBoxLayout(d)
                layout.addWidget(view)
                layout.addWidget(
                    add(
                        box(),
                        label("First 64 KB · UTF-8", "muted"),
                        None,
                        button("Close", d.accept),
                    )
                )
                self.message.setText("Preview ready")
                d.exec()

            self.run("Loading preview…", read, preview)
        else:
            self.error(
                STATUS[e.status][0]
                + " - "
                + e.reason
                + "\n"
                + str(e.path)
                + "\nCheck your project rules or choose another file."
            )

    def manual(self, replace=None):
        if not self.ready():
            return
        if replace:
            paths = [
                QFileDialog.getOpenFileName(self, "Resolve file", self.item["root"])[0]
            ]
        else:
            paths = QFileDialog.getOpenFileNames(self, "Add files", self.item["root"])[
                0
            ]
        if paths and paths[0]:
            self.add_paths(paths, replace)

    def add_paths(self, paths, replace=None):
        def read():
            p = self.project()
            return [p.inspect(f, "Resolved" if replace else "Manual") for f in paths]

        self.run("Checking files…", read, lambda rows: self.merge(rows, replace))

    def merge(self, rows, replace):
        if replace:
            self.entries.remove(replace)
        self.rows[self.mode] = unique(rows + self.entries)
        self.reset_filters()
        self.render()
        self.message.setText(
            "Review added files · folders expand unchecked"
            if rows
            else "No files to add. Check the folder and exclusion rules."
        )

    def dragEnterEvent(self, event):
        if (
            not self.job
            and event.mimeData().hasUrls()
            and all(u.isLocalFile() for u in event.mimeData().urls())
        ):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls()]
        if not self.item and len(paths) == 1 and Path(paths[0]).is_dir():
            self.set_project(paths[0])
        elif self.ready():
            if self.stack.currentIndex() != 0:
                self.switch(0)
            self.add_paths(paths)
        event.acceptProposedAction()

    def scroll_results(self):
        bar = self.workspace_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def dismiss_success(self):
        self.success.hide()
        self.workspace_scroll.verticalScrollBar().setValue(0)

    def success_panel(self):
        self.zip_name = label("", "hint")
        self.zip_name.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.zip_name.setSizePolicy(
            self.zip_name.sizePolicy().Policy.Ignored,
            self.zip_name.sizePolicy().Policy.Preferred,
        )
        self.zip_stats = label("")
        panel = add(
            box(True, "card", 9, 3),
            add(
                box(),
                label("Your ZIP is ready!", "title"),
                (self.zip_name, 1),
                self.zip_stats,
                button("Dismiss", self.dismiss_success, "flat"),
            ),
            add(
                box(),
                label("Attach the ZIP, then copy your message.", "muted"),
                button("Copy sharing message", self.copy_message),
                None,
                button(
                    "Copy ZIP", lambda: self.copy_zip(self.zip_path), "primary", "copy"
                ),
                button("Open folder", lambda: self.open_zip(self.first_path)),
                button("Copy path", lambda: self.copy_path(self.first_path)),
            ),
        )
        panel.hide()
        return panel

    def open_zip(self, path):
        self.message.setText(
            "Folder opened"
            if reveal(path)
            else "Could not open the folder. Check the ZIP path in History."
        )

    def copy_message(self):
        has_report = self.data["history"][0].get("report", False)
        message = self.messages[has_report].text().strip() or sharing_message(
            has_report
        )
        cb = QApplication.clipboard()
        cb.setText(message)
        self.message.setText(
            "Sharing message copied"
            if cb.text() == message
            else "Clipboard busy. Try again."
        )

    def copy_path(self, path):
        cb = QApplication.clipboard()
        cb.setText(str(path))
        self.message.setText(
            "Path copied"
            if cb.text() == str(path)
            else "Clipboard busy. Try Copy path again."
        )

    def update_progress(self, value):
        self.progress.setLabelText(
            "Verifying ZIP integrity…"
            if value >= 90
            else "Preparing ZIP…"
            if value >= 78
            else "Compressing selected files…"
        )
        self.progress.setValue(value)

    def review_size(self, plan):
        job = self.job
        job.accepted = False
        self.progress.hide()
        try:
            if not job.cancel.is_set():
                job.accepted = self.optimization_dialog(plan)
                self.item["pinned"] = sorted(plan.pinned)
                self.persist()
                self.render()
                if job.accepted:
                    self.progress.show()
        finally:
            job.resume.set()

    def optimization_dialog(self, plan):
        d = QDialog(self)
        d.setWindowTitle("Review export size")
        d.resize(min(self.width() - 30, 970), min(self.height() - 45, 610))
        stats = label("", "hint")
        stats.setWordWrap(True)
        notice = label("", "muted")
        notice.setWordWrap(True)
        table = QTableWidget(len(plan.files), 5)
        table.setHorizontalHeaderLabels(
            ["Project file", "Compressed", "Priority", "Decision", "Reason"]
        )
        table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(34)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setShowGrid(False)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for i, width in enumerate([120, 105, 105, 218], 1):
            table.setColumnWidth(i, width)
        rows = sorted(plan.files, key=lambda r: r["path"] not in plan.excluded)
        initial = set(plan.excluded)
        only = QCheckBox("Review Excluded Files")
        only.setToolTip(TIPS[only.text()])

        def chosen():
            return rows[table.currentRow()]

        def action(which):
            r = chosen()
            if which == "exclude":
                plan.exclude(r)
            else:
                plan.restore(r["path"], which == "pin")
            refresh()

        restore = button("Restore File", lambda: action("restore"))
        exclude = button("Exclude for size", lambda: action("exclude"))
        pin = button("Always Include", lambda: action("pin"))
        apply = button("Optimize Export", d.accept, "primary")

        def update_actions(*_):
            valid = table.currentRow() >= 0 and not table.isRowHidden(
                table.currentRow()
            )
            r = chosen()
            out = r["path"] in plan.excluded
            restore.setEnabled(valid and out)
            pin.setEnabled(valid and r["priority"] != "Protected")
            exclude.setEnabled(valid and not out and r["priority"] != "Protected")

        def refresh():
            table.setUpdatesEnabled(False)
            estimate = plan.current
            for i, r in enumerate(rows):
                path = r["path"]
                out = path in plan.excluded
                estimate += r["compressed"] * (int(path in initial) - int(out))
                table.setRowHidden(i, only.isChecked() and not out)
                for j, text in enumerate(
                    [
                        path,
                        size(r["compressed"]),
                        r["priority"],
                        "Excluded" if out else "Included",
                        plan.excluded.get(path, r["basis"]),
                    ]
                ):
                    item = QTableWidgetItem(text)
                    item.setToolTip(text)
                    if j == 3:
                        item.setForeground(
                            QColor(
                                ("#fbc175" if self.dark else "#965200")
                                if out
                                else self.accent
                            )
                        )
                    table.setItem(i, j, item)
            if table.currentRow() < 0 or table.isRowHidden(table.currentRow()):
                table.setCurrentCell(
                    next((i for i in range(len(rows)) if not table.isRowHidden(i)), -1),
                    0,
                )
            table.setUpdatesEnabled(True)
            n = len(plan.excluded)
            stats.setText(
                f"Original {size(plan.original)}     Estimated {size(estimate)}     Saved {size(max(0, plan.original - estimate))}     Included {len(rows) - n}     Excluded {n}"
            )
            notice.setText(
                f"Limit {size(plan.limit)} · {plan.margin}% reserve · budget {plan.budget:,} bytes. "
                + (
                    "Over budget. Exclude files, increase the limit, split or export full."
                    if estimate > plan.budget
                    else "Final size will be checked in bytes."
                )
            )
            apply.setEnabled(n < len(rows) and estimate <= plan.budget)
            update_actions()

        def increase():
            value, ok = QInputDialog.getInt(
                d,
                "Increase limit",
                "Maximum ZIP Size for this export (MB)",
                max(
                    plan.limit // 1000000 + 1,
                    int(plan.current * 100 / (100 - plan.margin) / 1000000) + 1,
                ),
                plan.limit // 1000000 + 1,
                100000000,
            )
            if ok:
                plan.limit = value * 1000000
                plan.excluded.clear()
                only.setChecked(False)
                refresh()

        def full():
            plan.full = True
            d.accept()

        def split():
            plan.split = True
            d.accept()

        blocked = sum(r["status"] == "Excluded" for r in plan.omitted)
        safety = label(
            f"Safety and project rules · {blocked} blocked separately. Review these in the main file list.",
            "muted",
        )
        safety.setWordWrap(True)
        layout = QVBoxLayout(d)
        layout.addWidget(
            add(
                box(True, "card", 14, 10),
                label("Review export size", "title"),
                stats,
                notice,
                add(
                    box(),
                    only,
                    None,
                    label(
                        "Local rules only · exclusions remove context from this ZIP.",
                        "muted",
                    ),
                ),
                (table, 1),
                add(box(), restore, pin, exclude, None),
                safety,
                add(
                    box(),
                    button("Cancel", d.reject),
                    None,
                    button("Increase limit", increase),
                    button("Split into ZIPs", split),
                    button("Export full", full),
                    apply,
                ),
            )
        )
        only.toggled.connect(refresh)
        table.currentCellChanged.connect(update_actions)
        refresh()
        result = d.exec()
        d.deleteLater()
        return bool(result)

    def export(self, copy):
        if (
            self.job
            or not any(e.selected for e in self.entries)
            or self.stack.currentIndex() != 0
        ):
            return
        p = self.item
        report = (
            self.report.content()
            if not self.mode and self.include.isChecked()
            else None
        )
        mode = (
            "Changes · " + MODES[self.source.currentIndex()] if self.mode else "Report"
        )
        entries = list(self.entries)
        options = dict(
            limit=self.limit.value() * 1000000 if self.prefs["smart"] else 0,
            margin=self.margin.value(),
            strategy=self.strategy.currentText(),
            automatic=self.prefs["automatic"],
            pinned=p.get("pinned", []),
        )

        def pack():
            job = self.job

            def review(plan):
                job.resume.clear()
                job.review.emit(plan)
                job.resume.wait()
                return job.accepted

            last = -1

            def progress(value):
                nonlocal last
                if value != last:
                    last = value
                    job.progress.emit(value)

            result = write_zip(
                self.project(),
                p["output"],
                p["name"],
                mode,
                entries,
                report,
                **options,
                review=review,
                progress=progress,
                cancelled=job.cancel.is_set,
            )
            paths = result if isinstance(result, list) else [result]
            from zipfile import ZipFile

            with ZipFile(paths[0]) as z:
                count = sum(n.startswith("files/") for n in z.namelist())
            return paths, paths[0].stat().st_size, count

        def done(result):
            paths, final_size, count = result
            path = paths[0]
            for output in reversed(paths):
                self.data["history"].insert(
                    0,
                    dict(
                        date=datetime.now().strftime("%Y-%m-%d  %H:%M"),
                        path=str(output),
                        report=bool(report),
                    ),
                )
            del self.data["history"][100:]
            self.last.show()
            self.zip_path = paths if len(paths) > 1 else path
            self.first_path = path
            self.zip_name.setText(
                self.zip_name.fontMetrics().elidedText(
                    path.name, Qt.ElideMiddle, max(180, self.width() - 610)
                )
            )
            self.zip_name.setToolTip(path.name)
            self.zip_stats.setText(
                f"{count} project file{'s' if count != 1 else ''} · {size(final_size)}"
            )
            if len(paths) > 1:
                self.zip_stats.setText(
                    f"{len(paths)} ZIPs · showing part 1 · see History"
                )
            self.dismiss_intro()
            self.success.setVisible(self.prefs["confirmation"])
            QTimer.singleShot(0, self.scroll_results)
            feedback = ["ZIP verified"]
            if copy or self.prefs["copy_zip"]:
                feedback.append(
                    "ZIP copied"
                    if self.copy_zip(paths if len(paths) > 1 else path)
                    else "Copy failed. Retry via Last ZIP."
                )
            if self.prefs["open_folder"]:
                feedback.append(
                    "Folder opened"
                    if reveal(path)
                    else "Could not open folder. Try Last ZIP."
                )
            self.message.setText(" · ".join(feedback))

        self.run(
            "Packing and verifying…",
            pack,
            done,
            packing=True,
        )

    def copy_zip(self, path):
        paths = path if isinstance(path, list) else [path]
        if not all(p.is_file() for p in paths):
            self.message.setText("ZIP moved or deleted. Create it again.")
            return False
        cb = QApplication.clipboard()
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        urls = data.urls()
        cb.setMimeData(data)
        current = cb.mimeData()
        ok = current is not None and current.urls() == urls
        self.message.setText(
            "ZIP copied · paste in Explorer"
            if ok
            else "Clipboard busy. Try Copy ZIP again."
        )
        return ok

    def last_menu(self):
        path = Path(self.data["history"][0]["path"])
        if not path.is_file():
            self.error(
                "This ZIP was moved or deleted. Find it in Explorer or create a new ZIP."
            )
            return
        d = QDialog(self)
        d.setWindowTitle("Last ZIP")
        d.resize(min(self.width() - 50, 650), 155)
        drag = DragLabel(path.name)
        drag.setWordWrap(True)
        drag.setToolTip(path.name)
        drag.path = path
        drag.setObjectName("title")
        drag.setCursor(Qt.OpenHandCursor)
        QVBoxLayout(d).addWidget(
            add(
                box(True, pad=12),
                drag,
                label("Drag the file name to share, or choose an action.", "muted"),
                add(
                    box(),
                    button("Copy ZIP", lambda: self.copy_zip(path), "primary", "copy"),
                    button(
                        "Copy path",
                        lambda: self.copy_path(path),
                    ),
                    button("Open folder", lambda: self.open_zip(path)),
                    button("Copy sharing message", self.copy_message),
                ),
            )
        )
        d.exec()

    def history_open(self, copy=False):
        i = self.history.currentRow()
        if i >= 0:
            path = Path(self.data["history"][i]["path"])
            if not path.is_file():
                self.error(
                    "This ZIP was moved or deleted. Find it in Explorer or create a new ZIP."
                )
            elif copy:
                self.switch(0)
                self.copy_zip(path)
            else:
                self.open_zip(path)

    def history_state(self):
        has = bool(self.history.count())
        self.history_empty.setVisible(not has)
        self.history.setVisible(has)
        for b in self.history_buttons:
            b.setEnabled(has)

    def clear_history(self):
        try:
            store.save(self.config, dict(self.data, history=[]))
        except OSError as exc:
            self.error(exc)
            return
        self.data["history"] = []
        self.history.clear()
        self.last.hide()
        self.history_state()
