"""Read the current files on disk. Comparisons never extract old blobs."""

import os
import re
import subprocess
import shutil
from datetime import datetime

from .files import Entry, unique

MODES = [
    "Working tree + untracked",
    "Untracked",
    "Modified (unstaged)",
    "Staged",
    "Since HEAD",
    "Since commit",
    "Since checkpoint",
    "Modified in last 24 hours",
]


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="")
    executable = shutil.which("git")
    if not executable:
        raise FileNotFoundError("Git unavailable. Use a checkpoint or date search.")
    overrides = []
    if args[0] in ("diff", "status"):
        # Clean/process filters can run helper programs while Git checks files.
        keys = git(root, "config", "--name-only", "--list", "-z")
        for key in keys.split("\0"):
            if key.startswith("filter.") and key.endswith((".clean", ".process")):
                overrides.extend(["-c", key + "="])
    p = subprocess.run(
        [
            executable,
            *overrides,
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.untrackedCache=false",
            "--no-pager",
            *args,
        ],
        check=False,
        cwd=root,
        env=env,
        capture_output=True,
        timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if p.returncode:
        raise ValueError(
            p.stderr.decode("utf8", "replace")[:400] or "Git comparison unavailable."
        )
    return p.stdout.decode("utf8", "replace")


def available(root):
    try:
        return git(root, "rev-parse", "--is-inside-work-tree").strip() == "true"
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def snapshot(project):
    return {
        "date": datetime.now().isoformat(timespec="seconds"),
        "files": {
            p.relative_to(project.root).as_posix(): [st.st_size, st.st_mtime_ns]
            for p in project.paths()
            if (st := p.stat())
        },
    }


def changes(project, mode, checkpoint=None, commit=""):
    root = project.root
    rows = []
    skip = [
        f":(exclude,glob,icase)**/{d}/**"
        for d in (
            "node_modules",
            ".venv",
            "venv",
            "__pycache__",
            "dist",
            "build",
            "target",
            ".cache",
            ".next",
        )
        if d in project.rules
    ]

    def add(ref, flag, why):
        if flag == "D":
            rows.append(Entry(root / ref, "Deleted", why))
        else:
            rows.append(
                project.inspect(ref, why, "New" if flag in ("A", "?") else "Modified")
            )

    if mode >= 6:
        if mode == 6 and not checkpoint:
            raise ValueError("Save a checkpoint before comparing.")
        old = checkpoint["files"] if mode == 6 else {}
        new = snapshot(project)["files"]
        cutoff = (datetime.now().timestamp() - 86400) * 1e9
        for ref, data in new.items():
            if mode == 7 and data[1] >= cutoff:
                add(ref, "M", "Last 24 hours")
            elif mode == 6 and old.get(ref) != data:
                add(ref, "M" if ref in old else "A", "Local checkpoint")
        for ref in old.keys() - new.keys():
            add(ref, "D", "Local checkpoint")
    elif mode in (0, 1):
        prefix = git(root, "rev-parse", "--show-prefix").rstrip("\n")
        records = git(
            root,
            "status",
            "--porcelain=v1",
            "-z",
            "--no-renames",
            "-uall",
            "--ignore-submodules=all",
            "--",
            ".",
            *skip,
        ).split("\0")
        for record in filter(None, records):
            x, y = record[:2]
            if mode == 1 and x != "?":
                continue
            add(
                record[3:].removeprefix(prefix),
                y if y != " " else x,
                "Untracked"
                if x == "?"
                else "Staged + unstaged"
                if x != " " and y != " "
                else "Staged"
                if x != " "
                else "Unstaged",
            )
    else:
        if mode == 5 and not re.fullmatch("[0-9a-fA-F]{4,64}", commit):
            raise ValueError("Enter a commit hash, e.g. from git log.")
        base = {2: [], 3: ["--cached"], 4: ["HEAD"], 5: [commit]}[mode]
        records = git(
            root,
            "diff",
            "--relative",
            "--name-status",
            "-z",
            "--no-renames",
            "--no-ext-diff",
            "--no-textconv",
            "--ignore-submodules=all",
            *base,
            "--",
            ".",
            *skip,
        ).split("\0")
        for flag, ref in zip(records[::2], records[1::2]):
            add(ref, flag, MODES[mode])
    return unique(rows)
