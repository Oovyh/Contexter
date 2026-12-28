"""Package the checked-out commit and describe the actual portable files."""

import hashlib
import io
import json
import platform
import re
import subprocess
from importlib.metadata import version
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def git(*args):
    return subprocess.check_output(["git", *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    commit = git("rev-parse", "HEAD").decode().strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Tracked files changed after checkout")
    release = re.search(
        r'VERSION = "([0-9.]+)"', Path("contexter/__init__.py").read_text()
    )[1]
    dist = Path("dist")
    base = f"Contexter-{release}"
    portable = dist / (base + "-windows-x64.zip")
    source = dist / (base + "-Source-Audit.zip")
    sbom = dist / "SBOM.cdx.json"
    components = []
    inventory = [
        f"# Build inventory for {commit}",
        "",
        f"CPython {platform.python_version()} x64",
        "",
        "Pinned inputs (includes testing and packaging tools)",
        "",
    ]
    for path in sorted(Path(".").glob("requirements*.txt")):
        for name, pin in re.findall(r"^([\w.-]+)==([\w.]+)", path.read_text(), re.M):
            if version(name) != pin:
                raise ValueError(f"Incorrect version of {name}")
            inventory.append(f"- {name} {pin}")
            components.append(
                dict(
                    type="library",
                    name=name,
                    version=pin,
                    purl=f"pkg:pypi/{name.lower()}@{pin}",
                )
            )
    components.append(
        dict(type="application", name="CPython", version=platform.python_version())
    )
    inventory += ["", "## Portable file hashes (SHA-256)", ""]
    with ZipFile(portable) as package:
        if package.testzip() or "Contexter/Contexter.exe" not in package.namelist():
            raise ValueError("Invalid portable ZIP")
        for member in sorted(package.namelist()):
            if member.endswith("/"):
                continue
            if re.search(
                r"(?i)(libcrypto|libssl|qopensslbackend|_ssl.pyd|_hashlib.pyd)", member
            ):
                raise ValueError(member)
            digest = sha(package.read(member))
            inventory.append(f"- {digest}  {member}")
            components.append(
                dict(
                    type="file",
                    name=member,
                    hashes=[{"alg": "SHA-256", "content": digest}],
                )
            )
    data = dict(
        bomFormat="CycloneDX",
        specVersion="1.6",
        version=1,
        metadata=dict(
            component=dict(
                type="application",
                name="Contexter",
                version=release,
                properties=[dict(name="git.commit", value=commit)],
            )
        ),
        components=components,
    )
    sbom.write_bytes((json.dumps(data, indent=2) + "\n").encode())
    with (
        ZipFile(io.BytesIO(git("archive", "--format=zip", "HEAD"))) as tree,
        ZipFile(source, "w", ZIP_DEFLATED) as out,
    ):
        for member in tree.namelist():
            if member.endswith("/"):
                continue
            if Path(member).suffix.lower() not in {
                ".py",
                ".md",
                ".txt",
                ".yml",
                ".svg",
                ".png",
                ".gif",
            } and member not in {"LICENSE", ".gitignore", ".gitattributes"}:
                raise ValueError(member)
            out.writestr(member, tree.read(member))
        out.writestr("SBOM.cdx.json", sbom.read_bytes())
        out.writestr("INVENTORY.md", "\n".join(inventory) + "\n")
        out.writestr("COMMIT.txt", commit + "\n")
    (dist / "SHA256SUMS.txt").write_bytes(
        "".join(
            f"{sha(p.read_bytes())}  {p.name}\n" for p in (portable, source, sbom)
        ).encode()
    )
    print(commit, len(components), "components")


if __name__ == "__main__":
    main()
