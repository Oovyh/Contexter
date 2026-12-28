import json
from pathlib import Path

from .files import DEFAULTS


def load(path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf8"))
    return dict(projects=[], theme="System", history=[])


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def recent(data, root):
    root = str(Path(root).resolve())
    projects = data["projects"]
    item = next((x for x in projects if x["root"] == root), None)
    if item:
        projects.remove(item)
    else:
        item = dict(
            root=root,
            name=Path(root).name,
            output=str(Path.home() / "Downloads" / "Contexter"),
            rules=DEFAULTS,
            checkpoint=None,
        )
    projects.insert(0, item)
    return item
