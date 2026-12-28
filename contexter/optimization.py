"""Local rules only. Priority never grants permission to read a file."""

from dataclasses import dataclass, field
from pathlib import PurePosixPath

SOURCE = set(
    "py pyw js jsx mjs cjs ts tsx c h cpp cc hpp cs java go rs rb php lua luau swift kt sql sh ps1 html css vue svelte dart gd scala r".split()
)
DOCS = set("md markdown txt rst pdf doc docx odt ipynb adoc tex".split())
MEDIA = set(
    "png jpg jpeg webp gif bmp tiff svg mp4 mov mkv webm avi mp3 wav ogg flac m4a aac".split()
)
BUILDS = set(
    "node_modules dist build target .cache __pycache__ .venv vendor bin obj".split()
)
STRATEGIES = ["Relevance first", "Largest savings first", "Preserve media"]


def classify(row, pinned):
    path = PurePosixPath(row["path"].casefold())
    ext = path.suffix[1:]
    direct = row["reason"] in ("Report", "Resolved", "Project search")
    if row["path"] in pinned:
        return "Protected", "Always include"
    if direct and (
        ext in SOURCE | DOCS or path.name in ("readme", "license", "dockerfile")
    ):
        return "Protected", "Referenced document or source"
    if direct or row["reason"] in ("Manual", "Authorized external"):
        return "High", "Referenced or added manually"
    if (
        ext in ("bak", "old", "backup", "tmp")
        or path.name.endswith("~")
        or {"backup", "backups"}.intersection(path.parts)
    ):
        return "Low", "Backup"
    if (
        ext in ("exe", "dll", "pdb", "pyc", "o", "class", "map")
        or BUILDS.intersection(path.parts)
        or path.name.endswith((".min.js", ".generated.cs"))
    ):
        return "Low", "Generated or dependency"
    if ext in SOURCE | DOCS or {"research", "docs", "results"}.intersection(path.parts):
        return "High", "Source, documentation or research"
    if ext in MEDIA:
        return "Low", "Unreferenced media"
    return "Medium", "Supporting file"


@dataclass
class Plan:
    files: list
    omitted: list
    limit: int
    margin: int = 1
    strategy: str = STRATEGIES[0]
    automatic: bool = True
    pinned: set = field(default_factory=set)
    excluded: dict = field(default_factory=dict)
    original: int = 0
    current: int = 0
    full: bool = False
    split: bool = False

    @property
    def budget(self):
        return self.limit * (100 - self.margin) // 100

    def rank(self):
        seen = set()
        for row in self.files:
            row["priority"], row["basis"] = classify(row, self.pinned)
        order = ["Protected", "High", "Medium", "Low"]
        for row in sorted(
            self.files, key=lambda r: (order.index(r["priority"]), r["path"])
        ):
            digest = row["sha256"]
            if digest in seen and row["priority"] in ("Medium", "Low"):
                row.update(priority="Low", basis="Duplicate content")
            seen.add(digest)

    def propose(self, measure):
        self.rank()
        self.current = self.original = measure()
        if not self.automatic or not self.limit or self.current <= self.budget:
            return

        def key(r):
            group = {
                "Duplicate content": 0,
                "Backup": 1,
                "Generated or dependency": 1,
                "Unreferenced media": 2,
            }
            return (
                0 if self.strategy == STRATEGIES[1] else group[r["basis"]],
                -r["compressed"],
                r["path"],
            )

        candidates = sorted(
            (
                r
                for r in self.files
                if r["priority"] == "Low"
                and not (
                    self.strategy == STRATEGIES[2]
                    and PurePosixPath(r["path"]).suffix[1:].lower() in MEDIA
                )
            ),
            key=key,
            reverse=True,
        )
        while candidates and self.current > self.budget:
            estimate = self.current
            while candidates and estimate > self.budget:
                r = candidates.pop()
                if len(self.excluded) + 1 == len(self.files):
                    self.current = measure()
                    return
                self.excluded[r["path"]] = r["basis"]
                estimate -= max(1, r["compressed"])
            self.current = measure()

    def restore(self, path, protect=False):
        self.excluded.pop(path, None)
        if protect:
            self.pinned.add(path)
            self.rank()

    def exclude(self, row):
        if row["priority"] != "Protected":
            self.excluded[row["path"]] = "Manual size review"
