"""Deterministic report parsing and filesystem policy."""

import os
import re
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote

DEFAULTS = """.env*
*.pem
*.key
*.ppk
*.kdb
*.ovpn
*.gpg
*.asc
*.der
*.p8
*.pkcs12
*.sqlite*
*.db
*.tfstate*
*.env.*
*.env
*.p12
*.pfx
*.kdbx
id_rsa*
id_ed25519*
id_ecdsa*
.ssh
.aws
.netrc
.npmrc
.pypirc
*credential*
*secret*
*token*
*password*
*.keystore
*.jks
.git
.svn
.hg
node_modules
.venv
venv
env
__pycache__
.cache
.pytest_cache
.ruff_cache
.mypy_cache
.tox
.next
.gradle
build
dist
target
bin
obj
coverage
*.pyc
*.zip
*.exe
*.dll
.DS_Store"""

EXT = r"(?:[a-zA-Z][\w+-]{0,11})"
NAME = r"[\w.@+~-]+"
TOKEN = re.compile(
    r"(?P<web>(?:[a-zA-Z]{2,}://|www\.)[^\s<>|]+)"
    r"|(?P<link>\[[^\]\n]*\]\((?:[^()\n]|\([^()\n]*\))*\))"
    r"""|(?P<quoted>`[^`\n]+`|"[^"\n]+"|'[^'\n]+')"""
    r"|(?P<unix>/[\w.@+%~-]+\.[a-zA-Z]{1,10}(?![\w./]))"
    r"|(?P<drive>/?[a-zA-Z]:/(?:[\w@+%~-]+ +)*[\w.@+%~-]+(?:/(?:[\w@+%~-]+ +)*[\w.@+%~-]+)*/?)"
    r"|(?P<spaced>(?:/?[a-zA-Z]:/|/)?(?:[\w.@+%~-]+/)+(?:[\w@+%~-]+ +)+[\w.@+%~-]+\.[a-zA-Z]{1,10})"
    r"|(?<![\w./\\@])(?P<plain>(?:/?[a-zA-Z]:/|/)?(?:[\w.@+%~-]+/)+[\w.@+%~-]*"
    rf"|{NAME}\.{EXT}|\.(?:env|gitignore|npmrc)|LICENSE|Dockerfile|Makefile)(?![\w(])"
)


def normalize(s):
    s = unquote(s.strip().strip("<>")).replace("\\", "/")
    if s.lower().startswith("file://"):
        s = s[7:]
        if s.lower().startswith("localhost/"):
            s = s[9:]
        if not s.startswith("/") and not re.match(r"^[A-Za-z]:/", s):
            return ""
    s = re.sub(r"^/([a-zA-Z]:/)", r"\1", s)
    s = re.sub(r"(?::\d+(?::\d+)?(?:-\d+)?|#L\d+(?:-L?\d+)?|\(\d+(?:,\d+)?\))$", "", s)
    if (
        s.startswith("//")
        or ":" in re.sub("^[a-zA-Z]:/", "", s)
        or any(ord(c) < 32 or c in '<>"|?*' for c in s)
        or any(PureWindowsPath(p).is_reserved() for p in s.split("/"))
    ):
        return ""
    return s


def parse(report):
    result = {}
    report = re.sub(r"(?ms)^[ \t]*\x60{3}[^\n]*\n(.*?)^[ \t]*\x60{3}", r" \1 ", report)
    report = report.replace("\\", "/")
    for m in TOKEN.finditer(report):
        raw = m[0]
        if m.lastgroup == "link":
            raw = raw.split("](", 1)[1][:-1].strip()
            raw = re.sub(r'\s+"[^"]*"$', "", raw)
        elif m.lastgroup == "quoted":
            raw = raw[1:-1]
        elif m.lastgroup == "web" and not raw.lower().startswith("file://"):
            continue
        else:
            raw = raw.rstrip(".,;)")
        s = normalize(raw)
        if not s or s in {".", "..", "/"} or re.fullmatch(r"[a-zA-Z]:/", s):
            continue
        if re.search(r"(^www\.|\.(com|org|net|io)(/|$)|^\d+/\d+$)", s, re.IGNORECASE):
            continue
        if "/" not in s and s not in (
            "LICENSE",
            "Dockerfile",
            "Makefile",
            "id_rsa",
            "id_ed25519",
        ):
            if m.lastgroup in ("quoted", "link") and re.fullmatch(r"[\w-]+", s):
                if (
                    s
                    in {
                        "docs",
                        "src",
                        "tests",
                        "lib",
                        "assets",
                        "config",
                        "scripts",
                        "public",
                        "data",
                        "resources",
                    }
                    or m.lastgroup == "link"
                ):
                    result.setdefault(s, None)
                continue
            if not re.fullmatch(rf"[^()=;{{}}]+\.{EXT}|\.[\w.-]+", s):
                continue
            if m.lastgroup in ("plain", "quoted") and not re.search(
                r"\.(?:mdx?|txt|rst|pyw?|pyi|[cm]?[jt]sx?|json[c5]?|ya?ml|toml|xml|csv|tsv|ini|cfg|conf|html?|s?css|less|vue|svelte|lua[u]?|rbxlx?|rbxmx?|java|kt|c|h|cpp|cc|hpp|cs|rs|go|swift|rb|sh|ps1|bat|php|sql|log|pdf|docx?|xlsx?|pptx?|svg|png|jpe?g|gif|webp|zip|pem|key|env|gitignore|npmrc|lock|dart|ipynb|tex|gradle|properties|proto|diff|patch|example|local)$",
                s,
                re.IGNORECASE,
            ):
                continue
        result.setdefault(str(Path(s)), None)
    return list(result)


@dataclass
class Entry:
    path: Path
    status: str
    reason: str
    size: int = 0
    selected: bool = False
    choices: list = field(default_factory=list)
    external: bool = False
    folder: bool = False


def linked(p):
    return p.is_symlink() or p.is_junction()


def walk(root):
    root = Path(root)
    if root.parent == root or str(root).startswith(("\\\\", "//")):
        raise ValueError("Choose a local project folder, not a drive or network share.")
    if not root.is_dir():
        raise ValueError("Project folder unavailable.")
    resolved = root.resolve()
    if resolved.parent == resolved or str(resolved).startswith(("\\\\", "//")):
        raise ValueError("Choose a local project directory.")
    return resolved


class Project:
    def __init__(self, root, rules=DEFAULTS):
        self.root = walk(root)
        self.rules = [r.strip().casefold() for r in rules.splitlines() if r.strip()]

    def excluded(self, p):
        name = p.name.casefold()
        rel = (
            p.relative_to(self.root).as_posix().casefold()
            if p.is_relative_to(self.root)
            else p.as_posix().casefold()
        )
        return any(fnmatchcase(rel if "/" in r else name, r) for r in self.rules)

    def inspect(self, path, reason="Report", status="Found", allow=False):
        p = Path(os.path.abspath(self.root / path))
        outside = not p.is_relative_to(self.root)

        def blocked(why):
            return Entry(p, "Excluded", why, external=outside)

        if str(p).startswith(("//", "\\\\")):
            return blocked("Network path")
        if outside and not allow:
            return blocked("Outside project · review")
        for part in reversed([p, *p.parents]):
            if not outside and (part == self.root or part in self.root.parents):
                continue
            if self.excluded(part) or part.name.endswith((" ", ".")):
                return blocked("Exclusion rule")
            if linked(part):
                return blocked("Link or junction")
        if not p.exists():
            return Entry(p, "Missing", reason, external=outside)
        if p.is_dir():
            return Entry(p, "Found", "Folder · expand", folder=True, external=outside)
        if not p.is_file():
            return blocked("Unsupported file")
        return Entry(p, status, reason, p.stat().st_size, True, external=outside)

    def paths(self, start=None):
        def error(exc):
            raise exc

        for base, dirs, files in os.walk(start or self.root, onerror=error):
            base = Path(base)
            dirs[:] = sorted(
                n for n in dirs if not self.excluded(base / n) and not linked(base / n)
            )
            for n in sorted(files):
                p = base / n
                if not self.excluded(p) and not linked(p) and p.is_file():
                    yield p

    def scan(self, report):
        entries = []
        index = None
        for ref in parse(report):
            row = self.inspect(ref)
            if (
                row.status == "Missing"
                and not row.external
                and not Path(ref).is_absolute()
            ):
                if index is None:
                    index = {}
                    for p in self.paths():
                        index.setdefault(p.name.casefold(), []).append(p)
                matches = index.get(row.path.name.casefold(), [])
                exact = [
                    p
                    for p in matches
                    if p.as_posix()
                    .casefold()
                    .endswith("/" + Path(ref).as_posix().casefold())
                ]
                if len(exact) == 1:
                    row = self.inspect(exact[0], "Project search")
                elif matches:
                    row.status = "Ambiguous"
                    row.reason = "Choose match"
                    row.choices = exact or matches
            entries.append(row)
        return unique(entries)


def unique(entries):
    return list({e.path: e for e in entries}.values())
