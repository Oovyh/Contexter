import hashlib
import json
import os
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest

from contexter import store
from contexter.archive import write_zip
from contexter.changes import available, changes, git, snapshot
from contexter.files import Project, parse, normalize


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "Demo"
    for f in [
        "src/main.py",
        "docs/Launch plan.md",
        "docs/東京.md",
        "HANDOFF.md",
        "a/x.txt",
        "b/x.txt",
        "node_modules/main.py",
        ".env.local",
        "credentials.json",
        "key.pem",
    ]:
        path = root / f
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f, encoding="utf8")
    return Project(root)


@pytest.mark.parametrize("section", [1, 2, 3])
def test_reports(project, section):
    report = (
        Path(__file__).with_name("fixtures.md").read_text("utf8").split("## ")[section]
    )
    entries = project.scan(report)
    assert len(entries) == [0, 2, 3, 3][section]
    assert all(e.selected for e in entries)


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        (r"E:\work\main.py", "E:/work/main.py"),
        ("/E:/work/a.md:100", "E:/work/a.md"),
        ("file:///E:/a%20b.md#L1", "E:/a b.md"),
        ("src/a.py:10:2", "src/a.py"),
        ("[plan](docs/A (v1).md)", "docs/A (v1).md"),
        ("E:/main.py", "E:/main.py"),
        ("/hello.md", "/hello.md"),
        ("E:/My Project/doc.md", "E:/My Project/doc.md"),
        ("E:/work/Launch plan.md", "E:/work/Launch plan.md"),
        ("`docs/東京.md`", "docs/東京.md"),
    ],
)
def test_paths(ref, expected):
    assert [Path(s).as_posix() for s in parse(ref)] == [expected]


def test_no_noise():
    assert not parse(
        "v1.4.0 2.0.1 foo.bar() `obj.attr` [a.py](https://site.test/a.py) https://foo.com/main.py"
    )
    assert not normalize("file://remote/path/test.md")
    assert not normalize("//server/share/file.md")


def test_resolve(project):
    absolute = project.root / "src/main.py"
    rows = project.scan(
        f"`{absolute}` src/main.py main.py [a]({absolute.as_uri()}) x.txt lost.md docs/ wrong/main.py"
    )
    assert [e.status for e in rows] == [
        "Found",
        "Ambiguous",
        "Missing",
        "Found",
        "Ambiguous",
    ]
    assert len(rows[1].choices) == 2
    assert rows[3].folder and not rows[3].selected
    assert sum(e.selected for e in rows) == 1


@pytest.mark.parametrize(
    "ref",
    [
        ".env.local",
        "key.pem",
        "credentials.json",
        "node_modules/main.py",
        ".git/config",
        "dist/a.txt",
        ".venv/p.py",
        "id_rsa",
        "auth-token.json",
    ],
)
def test_rules(project, ref):
    assert project.inspect(ref).status == "Excluded"


def test_custom(project):
    assert Project(project.root, "src/*.py").inspect("src/main.py").status == "Excluded"


def test_outside(project):
    f = project.root.parent / "other.txt"
    f.write_text("demo")
    row = project.scan("../other.txt")[0]
    assert row.external and not row.selected
    assert project.inspect(f, allow=True).selected


@pytest.mark.parametrize("kind", ["symlink", "junction"])
def test_links(project, kind):
    link = project.root / "loop"
    if kind == "junction":
        if os.name != "nt":
            pytest.skip("Windows junction")
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(project.root)], check=True
        )
    else:
        try:
            link.symlink_to(project.root, target_is_directory=True)
        except OSError as exc:
            pytest.skip(str(exc))
    assert project.inspect(link / "HANDOFF.md").status == "Excluded"
    assert not any(link in p.parents for p in project.paths())


def test_zip(project, tmp_path):
    rows = project.scan("src/main.py .env.local missing.md docs/東京.md")
    for report in [None, "original"]:
        path = write_zip(project, tmp_path, "demo", "Report", rows, report)
        with ZipFile(path) as z:
            assert z.testzip() is None
            assert ("AI_REPORT.md" in z.namelist()) == (report is not None)
            if report:
                assert z.read("AI_REPORT.md") == b"original"
            data = json.loads(z.read("manifest.json"))
            assert len(data["omitted"]) == 2 and len(data["files"]) == 2
            assert str(tmp_path).replace("\\", "/") not in json.dumps(data).replace(
                "\\\\", "/"
            )
            for item in data["files"]:
                raw = z.read("files/" + item["path"])
                assert hashlib.sha256(raw).hexdigest() == item["sha256"]
                assert len(raw) == item["size"]
    assert len(list(tmp_path.glob("*.zip"))) == 2


def test_collision_and_traversal(project, tmp_path):
    rows = []
    for parent in ["one", "two"]:
        f = tmp_path / parent / "demo.md"
        f.parent.mkdir()
        f.write_text("ok")
        rows.append(project.inspect(f, allow=True))
    with pytest.raises(ValueError, match="conflict"):
        write_zip(project, tmp_path, "Demo", "Report", rows)
    with pytest.raises(ValueError):
        write_zip(project, tmp_path, "../Demo", "Report", rows[:1])
    rows[0].path = project.root / ".." / "one" / "demo.md"
    with pytest.raises(ValueError):
        write_zip(project, tmp_path, "Demo", "Report", rows[:1])


def test_snapshot(project):
    assert not available(project.root)
    old = snapshot(project)
    (project.root / "HANDOFF.md").unlink()
    (project.root / "x.md").touch()
    (project.root / "src/main.py").write_text("new")
    assert sorted(e.status for e in changes(project, 6, old)) == [
        "Deleted",
        "Modified",
        "New",
    ]
    assert any(e.path.name == "x.md" for e in changes(project, 7))


def test_git(project):
    root = project.root
    git(root, "init")
    git(root, "add", "HANDOFF.md", "src", "docs")
    git(
        root,
        "-c",
        "user.name=Demo",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-m",
        "init",
    )
    head = git(root, "rev-parse", "HEAD").strip()
    (root / "src/main.py").write_text("updated")
    (root / "HANDOFF.md").unlink()
    (root / "new.txt").touch()
    git(root, "add", "new.txt")
    before = (root / ".git/index").read_bytes()
    assert available(root)
    assert "Deleted" in {e.status for e in changes(project, 0)}
    assert "x.txt" in {e.path.name for e in changes(project, 1)}
    assert len(changes(project, 2)) == 2
    assert changes(project, 3)[0].path.name == "new.txt"
    assert len(changes(project, 4)) == len(changes(project, 5, commit=head)) == 3
    assert (root / ".git/index").read_bytes() == before


def test_store(tmp_path):
    config = tmp_path / "settings.json"
    data = store.load(config)
    store.recent(data, tmp_path)
    store.recent(data, tmp_path)
    store.save(config, data)
    assert store.load(config) == data and len(data["projects"]) == 1
