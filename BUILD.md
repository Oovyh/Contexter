# Build and verify

## Check a download without running it

Download [the portable ZIP and SHA256SUMS.txt](https://github.com/Oovyh/Contexter/releases/tag/v1.2.1) to the same folder. In PowerShell there:

```powershell
$name = 'Contexter-1.2.1-windows-x64.zip'
$line = Get-Content .\SHA256SUMS.txt | Where-Object { $_.EndsWith("  $name") }
if (!$line -or (Get-FileHash $name -Algorithm SHA256).Hash -ne ($line -split ' ')[0]) {
    throw 'Missing or mismatched checksum'
}
```

Substitute the source pack or SBOM name to verify those files. Stop on mismatch. Hashes from the same release detect changed bytes but cannot authenticate a compromised publisher. The executable is unsigned. SmartScreen may show a warning. Keep protection enabled.

## Build from a trusted checkout

Windows 11 x64 with 64-bit CPython 3.12.10 and optional Git for change comparisons. Use a clean workspace. The following commands execute code and fetch packages. For read-only review see [AUDIT.md](AUDIT.md).

```powershell
py -3.12 -V
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --only-binary=:all: -r requirements-build.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python tools/build.py
```

To run from source use `.\.venv\Scripts\python main.py`. [requirements.txt](requirements.txt) includes runtime and test dependencies. [requirements-build.txt](requirements-build.txt) adds PyInstaller and build inputs. [tools/build.py](tools/build.py) renders the application icon, replaces the generated dist/Contexter directory and produces the portable ZIP. Close previous builds first. Set CONTEXTER_HOME to a fresh temporary directory for isolated QA.

## Trace the artifacts

[Windows build](.github/workflows/release.yml) uses a Windows 2025 x64 runner, SHA-pinned actions and read-only repository access. It runs Ruff and pip-audit separately from the build environment, tests and freezes the app. Tool versions are pinned at the top level. Their own dependencies, pip, runner image and package indexes may change.

From a clean Git checkout after building, run `.\.venv\Scripts\python tools/release.py`. This needs Git metadata and therefore cannot run from a source ZIP alone. It uses git archive HEAD for source, adds commit and inventory records, generates CycloneDX 1.6 JSON and hashes both ZIPs and the SBOM. The inventory includes test and build packages alongside runtime inputs, and hashes individual portable files. It does not decompose embedded binaries into every upstream component.

Compare the run's head SHA, tag target, source pack COMMIT.txt and SBOM git.commit. Compare the workflow artifact's inner files with release checksums. Upload to a GitHub Release is a separate maintainer action. ZIP timestamps, frozen code, compiler runtimes and runner versions can differ between builds. Byte-for-byte reproducibility has not been demonstrated.
