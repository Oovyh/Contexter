"""Build the portable Windows directory and ZIP from the repository root."""

import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path.cwd()))
from contexter import VERSION
from contexter.style import icon

app = QApplication([])
Path("build").mkdir(exist_ok=True)
if not icon("logo", size=256).pixmap(256, 256).save("build/logo.ico"):
    raise RuntimeError("Could not write Windows icon")
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--noupx",
        "--exclude-module",
        "_ssl",
        "--exclude-module",
        "_hashlib",
        "--add-data",
        "contexter/assets:contexter/assets",
        "--onedir",
        "--name",
        "Contexter",
        "--icon",
        "build/logo.ico",
        "--log-level",
        "WARN",
        "main.py",
    ],
    check=True,
)
out = Path("dist/Contexter")
# Qt hooks may collect optional TLS libraries from the build host.
for pattern in ("qopensslbackend.dll", "libcrypto*.dll", "libssl*.dll"):
    for dll in (out / "_internal").rglob(pattern):
        dll.unlink()
for filename in ("LICENSE", "THIRD_PARTY.md", "README.md"):
    shutil.copy(filename, out)
licenses = out / "licenses"
shutil.copytree("licenses", licenses)
shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python.txt")
package = distribution("pyinstaller")
license_file = next(p for p in package.files if str(p).endswith("licenses/COPYING.txt"))
shutil.copy(package.locate_file(license_file), licenses / "PyInstaller.txt")
print(
    shutil.make_archive(
        f"dist/Contexter-{VERSION}-windows-x64", "zip", "dist", "Contexter"
    )
)
