from zipfile import ZipFile

import pytest
from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from contexter import dropdown, store
from contexter.ui import Window


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    w = Window(tmp_path / "settings.json")
    w.show()
    for name in ("Harbor", "Northwind"):
        folder = tmp_path / name
        folder.mkdir()
        w.set_project(folder)
    w.report.setPlainText("Unsaved work")
    w.switch(3)
    app.processEvents()
    yield w
    w.close()
    app.processEvents()


def remove(w, index, confirm=True):
    dialogs = []

    def respond():
        dialog = QApplication.activeModalWidget()
        dialogs.append((dialog.text(), dialog.informativeText()))
        if confirm:
            next(b for b in dialog.buttons() if b.text() == "Remove project").click()
        else:
            QTest.keyClick(dialog, Qt.Key_Escape)

    name = w.data["projects"][index]["name"]
    row = w.saved_projects.layout().itemAt(index).widget()
    QTimer.singleShot(0, respond)
    row.findChild(QPushButton).click()
    assert dialogs == [
        (
            f"Remove {name} from Contexter?",
            (
                "This only removes the saved project from Contexter. "
                "Your original files and folders will not be deleted."
            ),
        )
    ]


def test_remove_inactive_or_cancel(window):
    w = window
    original = w.item
    w.name.setText("Unsaved name")
    w.searched = [True, True]
    remove(w, 0, False)
    assert w.projects.count() == 2
    remove(w, 1)
    assert w.item is original and w.projects.count() == 1
    assert w.name.text() == "Unsaved name" and all(w.searched)
    assert store.load(w.config)["projects"] == [original]
    assert w.report.toPlainText() == "Unsaved work"


def test_remove_active_last_restart_and_readd(window, tmp_path):
    w = window
    root = tmp_path / "Northwind"
    source = root / "notes.txt"
    source.write_text("intact")
    archive = tmp_path / "saved.zip"
    with ZipFile(archive, "w") as z:
        z.write(source, "notes.txt")
    before = archive.read_bytes()
    history = [{"date": "Today", "path": str(archive)}]
    w.data["history"] = history
    w.add_paths([source])
    while w.job:
        QTest.qWait(10)
    assert w.entries
    remove(w, 0)
    assert w.item["name"] == w.projects.currentText() == "Harbor"
    assert w.rows == [[], []]
    remove(w, 0)
    assert w.item is None and not w.projects.count() and w.projects.isHidden()
    assert not w.name.text() and not w.rules.toPlainText() and not w.output.text()
    assert "Choose folder" in w.root.text()
    assert w.report.toPlainText() == "Unsaved work"
    reopened = Window(w.config)
    assert reopened.item is None and reopened.data["history"] == history
    reopened.set_project(root)
    assert reopened.item["root"] == str(root)
    assert reopened.projects.count() == 1
    assert source.read_text() == "intact" and archive.read_bytes() == before
    reopened.close()


def test_removal_write_error(window, monkeypatch):
    def fail(*args):
        raise OSError("read only")

    errors = []
    window.error = errors.append
    monkeypatch.setattr(store, "save", fail)
    remove(window, 0)
    assert errors and len(window.data["projects"]) == window.projects.count() == 2
    assert window.item == store.load(window.config)["projects"][0]


def test_popup_placement():
    bounds = QRect(-800, 0, 800, 600)
    assert dropdown.placement(QRect(-100, 550, 160, 30), bounds, 240) == (
        QRect(-160, 310, 160, 240),
        True,
    )
    assert dropdown.placement(QRect(-760, 200, 160, 30), bounds, 450) == (
        QRect(-760, 230, 160, 370),
        False,
    )


def test_native_dropdown_scrolling_and_keyboard(window, monkeypatch):
    monkeypatch.setattr(dropdown, "motion_enabled", lambda: False)
    c = window.projects
    c.addItems([str(i) for i in range(25)])
    for index in (0, 2, 26, 4):
        c.setCurrentIndex(index)
        c.showPopup()
        QApplication.processEvents()
        assert c.popup.pos() == c.mapToGlobal(QPoint(0, c.height()))
        assert c.popup.width() == c.width()
        assert c.view().verticalScrollBar().maximum() > 0
        assert (
            c.view()
            .visualRect(c.model().index(index, 0))
            .intersects(c.view().viewport().rect())
        )
        QTest.keyClick(c.view(), Qt.Key_Escape)
        assert not c.popup.isVisible() and not c.fade.isVisible()
    window.project_list()
    c.showPopup()
    QTest.keyClick(c.view(), Qt.Key_Down)
    QTest.keyClick(c.view(), Qt.Key_Return)
    assert window.item["name"] == "Harbor"


def test_dropdown_motion_mouse_and_themes(window, monkeypatch):
    monkeypatch.setattr(dropdown, "motion_enabled", lambda: True)
    c = window.projects
    for theme in ("Light", "Dark", "System"):
        window.theme.setCurrentText(theme)
        QTest.mouseClick(c, Qt.LeftButton)
        QTest.qWait(max(250, QApplication.doubleClickInterval() + 50))
        assert (
            c.angle == 180 and c.popup.y() == c.mapToGlobal(QPoint(0, c.height())).y()
        )
        view = c.view()
        point = view.visualRect(c.model().index(1, 0)).center()
        name = c.itemText(1)
        QTest.mouseMove(view.viewport(), point)
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=point)
        QTest.qWait(180)
        assert window.item["name"] == name
        assert c.angle == 0 and not c.fade.isVisible()


def test_long_paths_and_contextual_help(window):
    w = window
    w.resize(900, 630)
    w.item.update(name="W" * 150, root="C:/" + "W" * 200)
    w.refresh_projects()
    QApplication.processEvents()
    assert w.stack.currentWidget().horizontalScrollBar().maximum() == 0
    assert w.root.toolTip() == w.item["root"]
    assert w.project_hint.isVisible()
    w.options["explanations"].setChecked(False)
    w.options["tooltips"].setChecked(False)
    assert w.project_hint.isHidden()
    w.refresh_projects()
    assert w.project_hint.isHidden()
