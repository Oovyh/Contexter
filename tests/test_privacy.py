import json
import socket
from zipfile import ZipFile

from contexter.archive import write_zip
from contexter.files import Project


def test_local_report_boundary(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError("Unexpected Python socket connection")

    monkeypatch.setattr(socket.socket, "connect", offline)
    root = tmp_path / "Sample"
    root.mkdir()
    (root / ".env").write_text("excluded marker")
    (root / "main.py").write_text("# synthetic")
    report = "private marker: main.py .env https://example.invalid/a.py"
    project = Project(root)
    rows = project.scan(report)
    for include in (False, True):
        path = write_zip(
            project, tmp_path, "Sample", "Report", rows, report if include else None
        )
        with ZipFile(path) as archive:
            names = {"files/main.py", "EXPORT_SUMMARY.md", "manifest.json"}
            if include:
                names.add("AI_REPORT.md")
                assert archive.read("AI_REPORT.md").decode() == report
            assert set(archive.namelist()) == names
            assert (
                json.loads(archive.read("manifest.json"))["omitted"][0]["path"]
                == ".env"
            )
            for name in names:
                data = archive.read(name)
                assert b"excluded marker" not in data
                if name != "AI_REPORT.md":
                    assert b"private marker" not in data
    assert (root / ".env").read_text() == "excluded marker"
    assert (root / "main.py").read_text() == "# synthetic"
