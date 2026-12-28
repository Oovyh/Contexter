import json
import time
from pathlib import Path
from zipfile import ZipFile

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from contexter.ui import Window


def test_desktop_flow(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    root = tmp_path / "Project"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "plan.md").write_text("OK")
    (root / "main.py").touch()
    (root / ".env").touch()
    window = Window(tmp_path / "config.json")
    errors = []
    window.error = errors.append
    window.show()

    def wait():
        end = time.monotonic() + 10
        while window.job:
            app.processEvents()
            time.sleep(0.005)
            assert time.monotonic() < end
        app.processEvents()
        assert not errors

    def click(text):
        b = next(b for b in window.findChildren(QPushButton) if b.text() == text)
        QTest.mouseClick(b, Qt.LeftButton)
        wait()

    window.options["open_folder"].setChecked(False)
    window.set_project(root)
    window.item["output"] = str(tmp_path / "Output")
    window.report.setPlainText("docs/ main.py .env")
    click("Find Files")
    assert len(window.entries) == 3
    window.table.setCurrentCell(0, 1)
    click("Expand")
    assert sum(e.selected for e in window.entries) == 1
    click("Select all")
    assert sum(e.selected for e in window.entries) == 2
    window.search.setText("main.py")
    click("Deselect all")
    assert sum(e.selected for e in window.entries) == 1
    window.include.setChecked(True)
    click("Create ZIP")
    with ZipFile(window.data["history"][0]["path"]) as z:
        assert set(z.namelist()) == {
            "AI_REPORT.md",
            "EXPORT_SUMMARY.md",
            "manifest.json",
            "files/docs/plan.md",
        }
    click("Recent File Changes")
    click("Save checkpoint")
    (root / "draft.md").touch()
    click("Find changes")
    assert [r.path.name for r in window.entries] == ["draft.md"]
    click("From AI Report")
    assert len(window.entries) == 3
    click("History")
    assert json.loads(window.config.read_text(encoding="utf8"))["history"]
    click("Clear history")
    assert not window.data["history"]
    assert list(Path(window.item["output"]).glob("*.zip"))
    window.close()
    assert not json.loads(window.config.read_text(encoding="utf8"))["history"]
    reopened = Window(window.config)
    assert not reopened.data["history"]
    reopened.close()
