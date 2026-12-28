<div align="center">
<img src="docs/logo.png" width="76" alt="Contexter logo">

# Contexter

**Turn AI reports into ready-to-share ZIPs.**<br>
Free, open source and local-first.

[![Windows build](https://github.com/Oovyh/Contexter/actions/workflows/release.yml/badge.svg)](https://github.com/Oovyh/Contexter/actions/workflows/release.yml)
[![MIT](https://img.shields.io/badge/license-MIT-4058da)](LICENSE)
[![Windows 11 x64](https://img.shields.io/badge/Windows_11-x64-166fbd)](BUILD.md)

**[Download v1.2.1 for Windows x64](https://github.com/Oovyh/Contexter/releases/download/v1.2.1/Contexter-1.2.1-windows-x64.zip)** · [User guide](docs/USER-GUIDE.md) · [Inspect the source pack](https://github.com/Oovyh/Contexter/releases/download/v1.2.1/Contexter-1.2.1-Source-Audit.zip)

![From a pasted report to three reviewed files and a verified ZIP](docs/demo.gif)
</div>

A coding assistant finishes a change. The next conversation needs the files behind its summary. Paste the report, check which files Contexter found and attach a small snapshot yourself. The matching runs on your PC using local rules. No account or model required.

## Quick start

1. Extract the entire portable ZIP and open **Contexter.exe** inside **Contexter**. Keep `_internal` beside it. The app is unsigned. Windows SmartScreen may warn you. Check the [release and hashes](https://github.com/Oovyh/Contexter/releases/tag/v1.2.1) before running it and keep protections enabled.
2. **Choose folder** → select your project → paste a report such as `Updated src/routes.py and tests/test_routes.py`.
3. Press **Ctrl+Enter**. Review checked paths, resolve uncertain matches and add any missing context. Read the report again or turn off **Include AI_REPORT.md**.
4. Choose **Create ZIP** or **Pack & Copy**. Inspect the archive before attaching it to a chat that accepts ZIPs.

## Choose what travels with the report

| Start with | What you can do |
| --- | --- |
| [AI report](docs/report.png) | Match Markdown links and paths, preview text and resolve duplicates. |
| [Recent changes](docs/changes.png) | Use Git, a saved checkpoint or the last 24 hours. Exports read current disk contents. |
| [Size budget](docs/settings.png) | Review proposed omissions based on actual compression or split into independent ZIPs. |
| [Saved projects](docs/manage.png) | Keep separate exclusions and destinations. Removing an entry leaves original files intact. |

![A duplicate name, a missing document and an excluded file in the light theme](docs/review.png)

## Privacy and review

No automatic upload or telemetry in the application code. **The complete report is included by default.** Filename rules cannot detect secrets inside files. Even omitted filenames may appear in the inventory. Use trusted folders and inspect the ZIP, including metadata. [Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Static audit](AUDIT.md)

## Build and contribute

Windows 11 x64 · CPython 3.12.10 · PySide6 Essentials · optional Git. Other platforms are unverified. From a clean checkout in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python tools/build.py
```

[Build details](BUILD.md) · [Architecture](docs/ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY.md)
