import time
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from contexter import store, ui
from contexter.guidance import CONTEXT, HELP


def wait(w):
    end = time.monotonic() + 10
    while w.job:
        QApplication.processEvents()
        time.sleep(0.005)
        assert time.monotonic() < end
    QApplication.processEvents()


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    monkeypatch.setattr(ui, "reveal", Mock(return_value=True))
    w = ui.Window(tmp_path / "settings.json")
    w.error = Mock()
    w.show()
    wait(w)
    yield w
    wait(w)
    w.close()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def project(w, tmp_path):
    root = tmp_path / "Demo"
    root.mkdir()
    (root / "app.py").write_text("sample")
    w.set_project(root)
    w.item["output"] = str(tmp_path / "out")
    w.report.setPlainText("Updated app.py and missing.md")
    w.scan()
    wait(w)


def test_defaults_and_existing_profile(window, tmp_path):
    w = window
    assert w.prefs == dict(
        open_folder=True,
        copy_zip=False,
        confirmation=True,
        include_report=True,
        smart=True,
        automatic=True,
        tooltips=True,
        explanations=True,
        guidance=True,
    )
    data = dict(
        theme="Dark",
        projects=[],
        history=[{"path": "sample.zip", "date": "today"}],
        custom=42,
    )
    store.recent(data, tmp_path).update(
        name="Old", rules="*.demo", output=str(tmp_path / "custom")
    )
    config = tmp_path / "legacy.json"
    store.save(config, data)
    legacy = ui.Window(config)
    assert legacy.item == data["projects"][0]
    assert store.load(config) == data
    for cb in legacy.options.values():
        cb.toggle()
    legacy.close()
    reopened = ui.Window(config)
    assert reopened.prefs == {key: not value for key, value in w.prefs.items()}
    for key, value in data.items():
        assert reopened.data[key] == value
    assert reopened.intro.isHidden()
    reopened.close()


def test_guidance_help_and_tooltips(window):
    w = window
    assert w.intro.isVisible()
    w.dismiss_intro()
    w.help_button.click()
    for i, context in enumerate(CONTEXT):
        w.switch(i)
        assert context in w.help_text.toPlainText()
    assert all(q in w.help_text.toPlainText() for q, _ in HELP)
    w.quick_start()
    assert w.intro.isVisible() and w.tabs[0].isChecked()
    assert all(b.toolTip() for b in w.findChildren(QPushButton))
    assert "clipboard" in w.pack.toolTip()
    e = QEvent(QEvent.ToolTip)
    assert not w.eventFilter(w.report, e)
    w.eventFilter(w.report, QFocusEvent(QEvent.FocusIn, Qt.TabFocusReason))
    assert w.tip_timer.isActive()
    w.options["tooltips"].toggle()
    w.options["explanations"].toggle()
    assert all(h.isHidden() for h in w.hints)
    assert w.eventFilter(w.report, e)
    assert "paths" in w.include.text() and w.report.accessibleName()
    reopened = ui.Window(w.config)
    assert reopened.intro.isHidden()
    reopened.close()


def test_first_export(window, tmp_path, monkeypatch):
    w = window
    root = tmp_path / "Example"
    root.mkdir()
    (root / "guide.md").write_text("hello")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(root))
    w.choose_button.click()
    w.item["output"] = str(tmp_path / "result")
    cb = Mock()
    cb.text.return_value = "Updated guide.md"
    monkeypatch.setattr(QApplication, "clipboard", lambda: cb)
    w.paste()
    w.scan()
    wait(w)
    w.create.click()
    wait(w)
    w.error.assert_not_called()
    path = Path(w.data["history"][0]["path"])
    with ZipFile(path) as archive:
        assert archive.read("files/guide.md") == b"hello" and archive.testzip() is None
    ui.reveal.assert_called_once_with(path)
    cb.setMimeData.assert_not_called()
    assert w.success.isVisible() and w.zip_name.text() == path.name
    assert ui.size(path.stat().st_size) in w.zip_stats.text()
    assert "1 project file" in w.zip_stats.text()
    assert "Folder opened" in w.message.text() and "copied" not in w.message.text()
    assert w.intro.isHidden() and store.load(w.config)["guided"]
    cb.mimeData.side_effect = lambda: cb.setMimeData.call_args.args[0]
    assert w.copy_zip(path)
    assert cb.mimeData().urls()[0].toLocalFile() == path.as_posix()
    w.copy_path(path)
    cb.setText.assert_called_with(str(path))


def test_export_options_and_explicit_copy(window, tmp_path):
    w = window
    project(w, tmp_path)
    w.copy_zip = Mock(return_value=True)
    for k in ("open_folder", "confirmation", "copy_zip"):
        w.options[k].toggle()
    w.export(False)
    wait(w)
    ui.reveal.assert_not_called()
    assert w.success.isHidden() and "ZIP copied" in w.message.text()
    w.copy_zip.assert_called_once()
    w.options["copy_zip"].toggle()
    w.export(True)
    wait(w)
    assert w.copy_zip.call_count == 2


def test_failure_never_reveals_or_copies(window, tmp_path):
    w = window
    project(w, tmp_path)
    (tmp_path / "Demo" / "app.py").unlink()
    w.copy_zip = Mock()
    w.export(True)
    wait(w)
    w.error.assert_called_once()
    assert "export folder" in w.error.call_args.args[0]
    ui.reveal.assert_not_called()
    w.copy_zip.assert_not_called()
    assert w.success.isHidden() and not w.data["history"]


def test_failed_followups(window, tmp_path):
    project(window, tmp_path)
    ui.reveal.return_value = False
    window.copy_zip = Mock(return_value=False)
    window.export(True)
    wait(window)
    assert window.success.isVisible()
    assert "Folder opened" not in window.message.text()
    assert "ZIP copied" not in window.message.text()


def test_filters_and_keyboard(window, tmp_path):
    w = window
    project(w, tmp_path)
    w.table.setCurrentCell(0, 1)
    w.toggle_current()
    assert not w.pack.isEnabled()
    w.filter.setCurrentText("Not Included")
    assert w.placeholder.isVisible()
    w.reset_filters()
    w.report.setPlainText("No paths here")
    w.scan()
    wait(w)
    assert w.placeholder.isVisible() and w.searched[0]
    w.switch(2)
    assert w.history_empty.isVisible()


@pytest.mark.skipif(ui.sys.platform != "win32", reason="Windows Shell only")
def test_windows_selection_api(tmp_path, monkeypatch):
    from contexter import shell

    path = tmp_path / "Test export.zip"
    path.touch()
    api = Mock()
    api.shell32.SHParseDisplayName.return_value = 0
    api.shell32.SHOpenFolderAndSelectItems.return_value = 0
    fallback = Mock()
    monkeypatch.setattr(shell.ctypes, "windll", api)
    monkeypatch.setattr(shell.QDesktopServices, "openUrl", fallback)
    assert shell.reveal(path)
    assert api.shell32.SHParseDisplayName.call_args.args[0] == str(path)
    assert api.shell32.SHOpenFolderAndSelectItems.call_args.args[1:] == (0, None, 0)
    api.ole32.CoTaskMemFree.assert_called_once()
    fallback.assert_not_called()
    api.shell32.SHOpenFolderAndSelectItems.return_value = -1
    shell.reveal(path)
    assert fallback.call_args.args[0].toLocalFile() == tmp_path.as_posix()


def test_sharing_preferences_and_report(window, tmp_path, monkeypatch):
    from zipfile import ZipFile

    w = window
    project(w, tmp_path)
    cb = Mock()
    monkeypatch.setattr(QApplication, "clipboard", lambda: cb)
    text = "# Notes\r\n\r\n| app.py | 東京 🚀 |\u00a0  \r\n"
    cb.text.return_value = text
    w.paste()
    w.scan()
    wait(w)
    w.export(False)
    wait(w)
    with ZipFile(w.zip_path) as z:
        assert z.read("AI_REPORT.md") == text.encode()
    w.copy_message()
    assert "AI_REPORT.md" in cb.setText.call_args.args[0]
    w.messages[True].setText("Review these files.")
    w.copy_message()
    cb.setText.assert_called_with("Review these files.")
    w.options["include_report"].setChecked(False)
    assert not w.include.isChecked()
    w.export(False)
    wait(w)
    with ZipFile(w.zip_path) as z:
        assert "AI_REPORT.md" not in z.namelist()
    w.copy_message()
    assert "AI_REPORT.md" not in cb.setText.call_args.args[0]
    w.limit.setValue(37)
    w.margin.setValue(3)
    w.strategy.setCurrentIndex(2)
    restored = ui.Window(w.config)
    assert (
        restored.limit.value(),
        restored.margin.value(),
        restored.strategy.currentIndex(),
    ) == (37, 3, 2)
    assert (
        restored.messages[True].text() == "Review these files."
        and not restored.include.isChecked()
    )
    restored.close()


def test_size_review_worker_cancel_and_commit(window, tmp_path):
    import random
    from zipfile import ZipFile

    w = window
    project(w, tmp_path)
    path = tmp_path / "Demo" / "scene.mp4"
    path.write_bytes(random.Random(2).randbytes(1_100_000))
    w.entries.append(w.project().inspect(path, "Folder"))
    w.limit.setValue(1)
    w.optimization_dialog = Mock(return_value=False)
    w.export(False)
    wait(w)
    assert not w.data["history"] and "cancelled" in w.message.text()
    assert not list((tmp_path / "out").iterdir())
    w.optimization_dialog.return_value = True
    w.export(False)
    wait(w)
    assert w.optimization_dialog.call_count == 2
    assert w.zip_path.stat().st_size <= 990000
    with ZipFile(w.zip_path) as z:
        assert "files/scene.mp4" not in z.namelist()
    assert "1 project file" in w.zip_stats.text()


def test_report_editor_preserves_unedited_unicode(window):
    w = window
    original = "a\u00a0b\r\n\r\nsecret"
    w.report.setPlainText(original)
    assert w.report.content() == original
    w.report.selectAll()
    w.report.insertPlainText("redacted\n")
    assert w.report.content() == "redacted\n"
