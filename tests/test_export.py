import json
import random
from concurrent.futures import CancelledError
from zipfile import ZipFile

import pytest

from contexter.archive import write_zip
from contexter.files import Project
from contexter.optimization import classify

REPORT = (
    "# 東京 🚀\r\n\r\n| File | Note |\r\n|---|---|\r\n| [a](a.py) | café\u00a0 |  \r\n"
)


@pytest.fixture
def sample(tmp_path):
    root = tmp_path / "Demo"
    root.mkdir()
    project = Project(root, ".env")

    def add(name, data, reason="Folder"):
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        return project.inspect(path, reason)

    def export(rows, **options):
        return write_zip(
            project,
            tmp_path / "out",
            "Demo",
            options.pop("mode", "Report"),
            rows,
            options.pop("report", REPORT),
            **options,
        )

    return add, export


def read(path):
    with ZipFile(path) as z:
        assert z.testzip() is None
        return json.loads(z.read("manifest.json")), z.read("EXPORT_SUMMARY.md").decode()


def test_compressible_no_dialog_exact_report(sample, tmp_path):
    add, export = sample
    rows = [
        add("a.py", b"x" * 12_000_000, "Report"),
        add(".env", b"ignored"),
        Project(tmp_path / "Demo").inspect("missing.md"),
    ]
    path = export(rows, limit=20_000, review=lambda _: pytest.fail("Unexpected review"))
    assert path.stat().st_size <= 19_800
    manifest, summary = read(path)
    assert manifest["format_version"] == 2
    assert manifest["files"][0]["priority"] == "Protected"
    assert not manifest["optimization"]["applied"]
    assert all(
        t in summary
        for t in (
            "AI_REPORT.md first",
            "a.py",
            "missing.md",
            "Exclusion rule",
            "Demo",
            "Report",
        )
    )
    assert str(tmp_path) not in summary
    with ZipFile(path) as z:
        assert z.read("AI_REPORT.md") == REPORT.encode()


@pytest.mark.parametrize(
    "mode,report", [("Changes · Git", REPORT), ("Report", None), ("Report", "")]
)
def test_no_report(sample, mode, report):
    add, export = sample
    path = export([add("file.md", b"doc")], mode=mode, report=report)
    assert read(path)[0]["report"] is None
    with ZipFile(path) as z:
        assert "AI_REPORT.md" not in z.namelist()


def test_optimization_review_and_restore(sample):
    add, export = sample
    rng = random.Random(12)
    clip = rng.randbytes(1_200_000)
    rows = [
        add("a.py", b"hello", "Report"),
        add("動画.mp4", clip),
        add("old.bak", rng.randbytes(100_000)),
        add("copy.bin", b"hello"),
        add("scene.wav", rng.randbytes(140_000), "Report"),
    ]

    def review(plan):
        assert plan.original > 1_000_000 and plan.current < plan.budget
        assert plan.excluded == {
            "old.bak": "Backup",
            "動画.mp4": "Unreferenced media",
            "copy.bin": "Duplicate content",
        }
        plan.restore("old.bak", True)
        plan.exclude(plan.files[0])
        assert "a.py" not in plan.excluded
        return True

    path = export(rows, limit=1_000_000, review=review)
    assert path.stat().st_size <= 990_000
    manifest, summary = read(path)
    assert len(manifest["files"]) == 3
    assert manifest["optimization"]["applied"]
    assert "Size · Unreferenced media" in summary
    assert rows[1].path.read_bytes() == clip
    with ZipFile(path) as z:
        assert z.read("files/old.bak") == rows[2].path.read_bytes()
        assert z.read("AI_REPORT.md") == REPORT.encode()


@pytest.mark.parametrize(
    "options",
    [{"automatic": False}, {"strategy": "Preserve media"}, {"pinned": ["movie.mp4"]}],
)
def test_no_auto_exclusion(sample, options):
    add, export = sample
    rows = [add("movie.mp4", random.Random(1).randbytes(100000)), add("a.py", b"x")]

    def review(plan):
        assert not plan.excluded
        plan.full = True
        return True

    path = export(rows, limit=50000, review=review, **options)
    assert path.stat().st_size > 50000 and read(path)[0]["optimization"]["override"]


def test_manual_and_increased_limit(sample):
    add, export = sample
    rows = [
        add("scene.mp4", random.Random(2).randbytes(60000), "Report"),
        add("a.py", b"x", "Report"),
    ]

    def review(plan):
        assert plan.files[0]["priority"] == "High" and not plan.excluded
        plan.exclude(plan.files[0])
        return True

    assert "Manual size review" in read(export(rows, limit=20000, review=review))[1]

    def increase(plan):
        plan.limit = 100000
        return True

    assert len(read(export(rows, limit=20000, review=increase))[0]["files"]) == 2


def test_split_and_impossible(sample, tmp_path):
    add, export = sample
    rows = [
        add(f"{i}.py", random.Random(i).randbytes(65000), "Report") for i in range(3)
    ]

    def split(plan):
        assert not plan.excluded
        plan.split = True
        return True

    with pytest.raises(ValueError, match="single file"):
        export(rows, limit=40000, review=split)
    with pytest.raises(ValueError, match="size limit"):
        export(rows, limit=1)
    assert not list((tmp_path / "out").iterdir())
    paths = export(rows, limit=90000, review=split)
    assert len(paths) == 3
    for i, path in enumerate(paths):
        assert path.stat().st_size <= 89100
        assert read(path)[0]["part"] == f"{i + 1} of 3"
        with ZipFile(path) as z:
            assert z.read("AI_REPORT.md") == REPORT.encode()
            assert z.read(f"files/{i}.py") == rows[i].path.read_bytes()


@pytest.mark.parametrize("when", [1, 78, 90])
def test_cancel_cleanup(sample, tmp_path, when):
    add, export = sample
    rows = [add("a.py", b"abc" * 1_000_000)]
    progress = []
    with pytest.raises(CancelledError):
        export(
            rows,
            progress=progress.append,
            cancelled=lambda: bool(progress and progress[-1] >= when),
        )
    assert not list((tmp_path / "out").iterdir())


def test_large_incompressible_and_margin(sample):
    add, export = sample
    rows = [
        add("main.py", b"source", "Report"),
        add("movie.mp4", random.Random(55).randbytes(20_500_000)),
    ]

    def review(plan):
        assert plan.original > 20_000_000 and plan.budget == 19_600_000
        assert plan.excluded == {"movie.mp4": "Unreferenced media"}
        return True

    path = export(rows, limit=20_000_000, margin=2, review=review)
    assert (
        path.stat().st_size <= 19_600_000
        and read(path)[0]["files"][0]["path"] == "main.py"
    )


@pytest.mark.parametrize(
    "path,reason,priority",
    [
        ("docs/readme.md", "Report", "Protected"),
        ("src/a.py", "Folder", "High"),
        ("notes.csv", "Folder", "Medium"),
        ("scene.mp4", "Report", "High"),
        ("data.bmp", "Manual", "High"),
        ("build/a.exe", "Folder", "Low"),
        ("vendor/lib.js", "Folder", "Low"),
        ("research/data.csv", "Folder", "High"),
    ],
)
def test_rules(path, reason, priority):
    assert classify({"path": path, "reason": reason}, set())[0] == priority


def test_actual_size_overrules_estimate(sample, tmp_path, monkeypatch):
    from contexter import archive

    add, export = sample
    original = archive.metadata

    def add_unplanned_bytes(z, docs):
        original(z, docs)
        if z.filename:
            z.comment = b"x" * 10000

    monkeypatch.setattr(archive, "metadata", add_unplanned_bytes)
    with pytest.raises(ValueError, match="size budget"):
        export([add("main.py", b"OK", "Report")], limit=5000)
    assert not list((tmp_path / "out").iterdir())
