# How Contexter builds a snapshot

```mermaid
flowchart TD
    A[Plain text report] --> B[Parse and normalize references]
    B --> C[Project policy and local search]
    D[Git paths or local metadata] --> C
    E[Manual paths] --> C
    C --> F[Review and select in one mode]
    F --> G[Recheck and stage compressed files]
    A -->|Optional report in Report mode| G
    G --> H[Measure and review if over budget]
    H --> I[Write metadata and verify CRC and size]
    I --> J[Local ZIP or parts]
    J --> K[Optional clipboard or Explorer]
    L[Local settings JSON] <--> F
```

There is no model inference, AI API or remote matching. The report can come from any text source. Rules and the current filesystem determine matches. Timestamps, environment and file changes can affect output.

## From text to rows

[files.py](../contexter/files.py) tokenizes Markdown links, quoted names, plain paths and file URLs. It normalizes separators, percent escapes and common line suffixes, rejects unsupported forms and deduplicates references. Heuristics filter web addresses and likely version strings. They can miss unusual names or match incidental text.

`Project.inspect` forms an absolute path, checks project membership and applies component-level exclusions and link checks. `Project.scan` tries direct lookup first. For a missing relative path it lazily walks allowed directories once, indexes case-folded basenames and accepts a unique suffix match. Otherwise candidates require review. Missing absolute paths do not trigger this search. External files require explicit approval and a second policy check.

[changes.py](../contexter/changes.py) reads NUL-delimited Git status or diff names, or compares a map of relative names to size and nanosecond mtime. The 24-hour option uses a moving cutoff. No historical blobs are extracted. A deletion has no payload.

## Desktop state

[main.py](../main.py) starts Qt Widgets. [ui.py](../contexter/ui.py) owns the stacked pages, independent row lists, filters and dialogs. `Job` uses QThread for scans, Git, preview reads and packing. Signals return results and progress. Size review pauses the worker on an event while the GUI receives the decision. Settings writes and some path checks run synchronously. [dropdown.py](../contexter/dropdown.py), [style.py](../contexter/style.py) and [guidance.py](../contexter/guidance.py) supply project selection, appearance, icons and help.

[store.py](../contexter/store.py) resolves project roots and maintains a recent-first list. A temporary JSON file replaces settings on save. Project rules, export paths, pins and checkpoints are separate from global preferences and history. Removing an entry saves the reduced list first. [shell.py](../contexter/shell.py) implements Windows selection and Unicode paste handling.

## Export contract

1. [archive.py](../contexter/archive.py) checks status, selection, paths, sizes and case-insensitive collisions. Internal names are relative under `files/`. Approved external files use `files/external/<basename>`.
2. Stream files in 1 MiB chunks to a temporary DEFLATE ZIP, calculating SHA-256 and counting bytes. ReportEditor retains the original full paste when possible. After editing, the current text is used. A nonempty enabled report is encoded as UTF-8 once per ZIP, outside `files/`.
3. [optimization.py](../contexter/optimization.py) ranks by selection origin, path, extension, pinned paths and duplicate digest. The budget is the integer byte limit times (100 minus margin) divided by 100. Compressed member lengths, headers and recompressed metadata inform review. Only low-priority candidates are automatically proposed. The user can restore, protect, split or override.
4. Reuse compressed members, add summary and JSON manifest (format 2), check the final byte limit unless overridden and read back for CRC errors. Splitting groups whole files and subdivides groups that still exceed budget. Each part describes omissions. The writer reserves fresh names exclusively and replaces its own placeholders. This is not a transaction across multiple files or a filesystem snapshot.

See [audit boundaries](../AUDIT.md) and [build inventory](../BUILD.md).
