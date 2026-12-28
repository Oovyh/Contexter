from zipfile import ZipFile
from pathlib import Path
import json
import pytest
from contexter import changes
from contexter.files import Project
from contexter.archive import write_zip


def test_outside_manifest(tmp_path):
    root = tmp_path / "Project"
    root.mkdir()
    project = Project(root)
    private = tmp_path / "private"
    private.mkdir()
    f = private / "note.md"
    f.write_text("demo")
    item = project.inspect(f, allow=True)
    path = write_zip(project, tmp_path, "Project", "Report", [item])
    with ZipFile(path) as archive:
        assert archive.read("files/external/note.md") == b"demo"
        assert "private" not in archive.read("manifest.json").decode()
        assert (
            json.loads(archive.read("manifest.json"))["files"][0]["path"]
            == "external/note.md"
        )


def test_recheck_and_cleanup(tmp_path, monkeypatch):
    file = tmp_path / "readme.md"
    file.write_text("v1")
    p = Project(tmp_path)
    rows = p.scan("readme.md")
    file.write_text("different")
    with pytest.raises(ValueError):
        write_zip(p, tmp_path, "Test", "Report", rows)
    monkeypatch.setattr(ZipFile, "testzip", lambda _: "bad-file")
    with pytest.raises(ValueError, match="integrity"):
        write_zip(p, tmp_path, "Test", "Report", p.scan("readme.md"))
    assert not list(tmp_path.glob("*.zip"))
    assert file.read_text() == "different"


def test_no_git_binary(tmp_path, monkeypatch):
    monkeypatch.setattr(changes.shutil, "which", lambda _: None)
    assert not changes.available(tmp_path)
    (tmp_path / "new.py").touch()
    assert changes.changes(Project(tmp_path), 7)[0].path.name == "new.py"


def test_drive_root(tmp_path):
    with pytest.raises(ValueError):
        Project(Path(tmp_path.anchor))


def test_nested_git(tmp_path):
    changes.git(tmp_path, "init")
    root = tmp_path / "module"
    root.mkdir()
    (tmp_path / "other.md").touch()
    (root / "test.txt").touch()
    rows = changes.changes(Project(root), 0)
    assert [row.path for row in rows] == [root / "test.txt"]
