# Source review · v1.2.1

This is a maintainer review of the public source and packaging configuration, not an independent certification. The review covers application modules, entry point, assets, test code, build scripts and workflow. It does not establish absence of malware or independently audit every upstream library, runner or operating system component.

## Inspect without launching Contexter

1. Read the tagged files in GitHub or download **Contexter-1.2.1-Source-Audit.zip**. Use an updated archive viewer to inspect names first. The pack contains text, SVG, PNG and GIF documentation assets. No installer, EXE, compiled library or virtual environment is required.
2. Compare `COMMIT.txt` with the tag and Actions run. Compare each tracked file with the same path in that commit. The three generated additions are `COMMIT.txt`, `INVENTORY.md` and `SBOM.cdx.json`. The latter lists build inputs and portable file hashes.
3. Open source as plain text with editor tasks and workspace extensions disabled. Start at [main.py](main.py), then follow the [data flow](docs/ARCHITECTURE.md). Read scripts and tests as text too. Do not run setup, tests, build commands or pasted report content for static review.
4. Optionally use trusted tools already installed, from outside the extracted tree. Replace `source` with its path.

```powershell
rg -n 'subprocess|ctypes|clipboard|openUrl|socket|http|eval\(|exec\(' source/contexter source/main.py
rg -n 'open\(|write|replace\(|unlink|resolve\(|junction|symlink|allow=' source/contexter
ruff check --isolated --no-cache --select E9,F,S source/contexter source/main.py source/tools
```

Read hits in context. Qt dialog `exec()` starts an event loop. Repository tests and packaging tools have different privileges and purposes from the desktop app. These searches alone cannot prove safety.

## Operations and boundaries

| Area | Source and reason | Finding or limitation |
| --- | --- | --- |
| Input | [files.py](contexter/files.py) parse, normalize and Project.scan | Regular expressions and URL decoding only. No shell evaluation of the report. A convincing but irrelevant filename can select an eligible file. Large inputs can consume substantial resources. |
| Filesystem | Project.inspect, paths and [ui.py](contexter/ui.py) action | Reads directory entries and metadata, previews up to 65,536 bytes, reads selected files fully for export. Direct UNC and drive-root project choices are rejected. The selected root is resolved. Links and junctions below it are skipped. Mapped drives, hard links and races are outside this boundary. |
| Traversal | Project.inspect and [archive.py](contexter/archive.py) selection | Absolute normalization and membership check gate outside paths. Approval applies individually. Rechecks eligibility, path and size. Rejects unsafe member components, reserved names, conflicts and duplicate names. Same-size changes and concurrent replacement can escape detection. Use stable directories. |
| Secrets | files.DEFAULTS and Project.excluded | Default globs cover common environment files, private keys, credential-like names, VCS and build folders. Users can replace rules. No credential-store API or content secret scanner found. Files, report and even omitted names may expose information. |
| Writes and deletion | [store.py](contexter/store.py), ui.Window and archive.write_zip | Creates settings directory, writes a sibling temporary JSON and replaces settings. Creates export directories, staged partials and exclusive output names. Cleanup unlinks staged files and newly reserved outputs on failure. Abnormal termination can leave data. No project-delete operation. Choose separate trusted output and profile folders. |
| ZIP | archive.documents, write_zip, partition | Includes selected file bytes, project and omission metadata, timestamps, hashes and optional report. Staging can contain files later omitted. CRC checks detect corruption, not malicious content. No encryption. |
| Network and telemetry | main.py and application imports and call sites | No application HTTP client, upload, remote AI, analytics, account or update path identified. Qt networking components may ship. Git, shell, synced paths and clipboard services are outside the Python check. Build and CI contact package services. |
| Processes | [changes.py](contexter/changes.py) git, ui.Window.location and open_file | Git via PATH with argument arrays, no pager, limited commit syntax, disabled optional locks, prompts, protocol use and filesystem monitor. Filter overrides for diff/status and no external diff or text conversion for diff. Git configuration is still trusted. User actions can launch Explorer or Notepad for supported text extensions. |
| Clipboard and OS | [shell.py](contexter/shell.py), ui.ReportEditor, copy_zip, copy_message and [dropdown.py](contexter/dropdown.py) | Paste reads text including bounded Windows Unicode access. Copy writes URLs or text and checks the result. Shell selection reveals a ZIP with local folder fallback. Windows animation preference is read. No periodic clipboard polling found. |
| Persistence | main.py, store.save, Window.remove_project and clear_history | Unencrypted local JSON, no startup registration found. History stores paths and a report flag. Custom messages persist. See [retention](PRIVACY.md). |

## Findings and checks

- **Fixed before release.** Clearing history used to change only memory. Closing immediately retained private paths. [Desktop regression](tests/test_ui.py) failed before the fix. History now saves before the view clears and the test checks disk and reopening. ZIPs stay intact.
- **Packaging change.** A trial build collected OpenSSL 3.0.16, which predates [upstream security fixes](https://www.openssl-library.org/news/openssl-3.0-notes/). No application TLS use was identified. The build excludes optional Python SSL and OpenSSL hash extensions and removes optional OpenSSL DLLs from the generated directory. The inventory gate rejects their return. A Windows portable smoke export verified SHA-256 using the built-in Python fallback.
- **Local validation.** Windows 11 x64, CPython 3.12.10, 81 tests passed. [Core](tests/test_core.py) covers traversal, links, exclusions and unchanged Git index in a fixture. [Safeguards](tests/test_safeguards.py) covers cleanup and external names. [Export](tests/test_export.py) covers sizing, cancellation and report preservation. [Privacy](tests/test_privacy.py) rejects Python socket connect during a synthetic scan/export and verifies exact member sets with and without report text. This is not a packet capture or a native sandbox.
- **Static and dependency checks.** Ruff checks Python errors and selected security rules. The workflow excludes assertions, reviewed subprocess calls and some exception-handling rules. A broader check also flagged implicit zip length behavior in Git pair parsing (B905). pip-audit 2.10.1 reported no known advisories for the 14 pinned Python distributions at review time. It does not cover CPython, bundled native code, operating system libraries, Git or every transitive CI tool. CPython 3.12.10 predates later [security releases](https://www.python.org/downloads/release/python-31210/). Reassess the runtime and Qt before future builds.

[Build provenance](BUILD.md) · [Report a concern](SECURITY.md)
