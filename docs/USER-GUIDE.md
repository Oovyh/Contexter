# Your first Contexter ZIP

Contexter gathers files from a project already on your PC. You decide what to share and where to send it. Try a small, non-sensitive folder first.

## From download to attachment

1. Open [v1.2.1 on GitHub Releases](https://github.com/Oovyh/Contexter/releases/tag/v1.2.1). Under **Assets**, download **Contexter-1.2.1-windows-x64.zip**. The Source Audit pack and GitHub source archives are for reading or building.
2. Compare the download with [SHA256SUMS.txt](https://github.com/Oovyh/Contexter/releases/download/v1.2.1/SHA256SUMS.txt) using the [verification steps](../BUILD.md). Right-click the ZIP in Explorer → **Extract All**. Choose a writable location.
3. Open the extracted **Contexter** folder and run **Contexter.exe**. Leave **_internal** in place. The executable is unsigned. SmartScreen may warn you. Keep Windows protections enabled and stop if you cannot verify the download.

![First launch with the four quick-start steps](start.png)

4. Click **Choose folder** (Ctrl+O). For a report mentioning `src/routes.py`, select the folder containing `src`. Confirm the full path next to **Project Folder**.
5. Copy the assistant's final message. For practice, create a file called `notes.txt` in your test folder and copy this sentence instead: `Updated notes.txt and reviewed missing.md.`
6. In **From AI Report**, click **Paste** (Ctrl+Shift+V replaces all text) or paste into the editor. Remove credentials, customer names and private paths. Turn off **Include AI_REPORT.md** if the recipient only needs the files.

![Pasted report with the project root and inclusion switch visible](paste.png)

7. Click **Find Files** or press Ctrl+Enter. A new scan replaces the current list. Add manual files afterwards.
8. Check the paths and selected count. Double-click to preview or resolve. With the practice sentence, keep `notes.txt` and leave the nonexistent document unresolved. Clear search and status filters to see hidden checks.

![Three resolved paths in the sample project](report.png)

9. Choose **Create ZIP** (Ctrl+E). Explorer opens by default after verification. The default destination is `Downloads\Contexter` under your home directory. Look inside the ZIP. Inspect `files/`, `manifest.json`, `EXPORT_SUMMARY.md` and, if present, `AI_REPORT.md`.
10. Drag the ZIP into the new assistant's chat or use its attachment picker. Confirm the file is attached before sending. If the service rejects ZIPs, check its format and size policy. Contexter does not send anything for you.

![Verified ZIP with copy and folder actions](export.png)

Try asking the recipient: “Read EXPORT_SUMMARY.md and inspect the attached files. Tell me which dependencies you still need.”

## Review the results

![Light theme showing each main review state](review.png)

| Status | Next step |
| --- | --- |
| Found | Check the full path. Double-click a file for a text preview (up to 64 KiB). Expand folders and select their contents explicitly. |
| Multiple Matches | Choose **Resolve** and pick the right path, for example `src/config.py` versus `tests/config.py`. A partial path can require review even with one candidate. |
| Missing | Locate the file manually or leave it out. Try a project-relative path instead. |
| Not Included | Read **Details**. An outside file needs explicit approval. External folders cannot be included wholesale. A rule or link restriction still applies. |

Use **Add files** or drop local files into the window. Space toggles a highlighted eligible row. **Select all** and **Deselect all** affect visible rows only. **Remove** removes a row from the list. Right-click for additional actions. Recheck the list after editing a report.

## Switch projects and set exclusions

Choose another folder to save it, then use the **Project Folder** dropdown to return. Check the report before scanning a different project. Under **Settings**, edit the name, export folder and exclusions, then click **Save project settings** and rescan. Use one case-insensitive pattern per line. `*.log` matches names and `private/*` matches relative paths. Keep the default sensitive-file patterns. **Restore defaults** replaces custom rules.

![Project list, export folder and exclusion rules](manage.png)

**Remove project** in **Manage Projects** asks for confirmation. **It never deletes the original project files or folders.** It forgets the entry, rules, destination, protected paths and checkpoint. Existing ZIPs, History and the report remain. Removing the active entry clears both selections and selects another saved project if available. Add the folder again to start with defaults.

## Find recent changes

![Last 24 hours comparison without Git](changes.png)

Open **Recent File Changes**, choose a comparison and click **Find changes**. The report and changes lists have separate selections. Changes exports omit the report.

- Without Git, click **Save checkpoint** before editing. Later choose **Since checkpoint**. Saving again replaces that baseline. This compares names, times and sizes. Preserved timestamps and sizes can hide edits.
- **Modified in last 24 hours** uses modification time and cannot see deletions.
- With a trusted Git repository, choose working tree with untracked files, untracked only, unstaged, staged, since HEAD or since a commit hash. Renames may appear as deletion plus addition. Deleted paths are informational. **Even Staged exports the current file**, including later edits.

## Settings and size limits

![Appearance, behavior, guidance and size controls](settings.png)

Global settings save immediately. Choose **System**, **Light** or **Dark**. Enable tooltips, contextual explanations or first-time guidance as needed. **?** or **F1** opens offline help for the current screen. **Quick start** restores the introductory steps.

**Smart Size Management** defaults to 500 MB with a 1% reserve (495 MB usable). One MB is 1,000,000 bytes. For a service with a 20 MB cap, choose 20 MB and keep a margin. Disable size management for unrestricted exports.

When the compressed archive exceeds the budget, review the proposal. **Relevance first** favors removal of low-priority duplicates, backups and generated files before indirect media. **Largest savings first** sorts low-priority candidates by compressed size. **Preserve media** skips automatic media removal. Disable automatic exclusion for manual decisions.

Restore a file for this export or choose **Always Include** to protect it in this project. Protection cannot override exclusions. Confirm with **Optimize Export**, increase the limit, export full or split into independent ZIPs. Each part repeats the report when enabled and its own inventory. Send all required parts. A single oversized file cannot be split. Optimization leaves the bytes of retained files unchanged.

## Clipboard and history

**Pack & Copy** (Ctrl+Shift+C) copies file references for all parts. Try Ctrl+V in Explorer. **Copy path** copies plain text. **Copy sharing message** replaces the clipboard, so attach first. Customize the two messages in Settings. Automatic copying starts off. Automatic Explorer opening and confirmation start on. Change each separately under **Export behavior**.

![Local export history](history.png)

Use **Last ZIP** for quick access or **History** for the last 100 archive entries. **Clear history** keeps the ZIPs. Delete unwanted exports yourself in Explorer.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| App cannot start | Extract again with all folders intact. Verify x64 Windows and the hash. Respect security warnings. |
| Nothing found | Check the root, exclusions and spelling. Try `src/main.py:42` or a Markdown link. Add unusual names manually. |
| ZIP unavailable or preview fails | Confirm the file still exists. Close writers, rescan, and choose a writable private folder with room for staging and output. |
| Git choices unavailable | Check that Git is on PATH and the folder belongs to a trusted repository, or use a local comparison. |
| Copy or reveal fails | Open the saved export folder yourself and drag the verified file. A moved ZIP must be located or recreated. |
| Limit still exceeded | The report, inventory and protected files may exceed the budget. Review what the recipient needs before increasing it. |

[Privacy checklist](../PRIVACY.md) · [Back to Contexter](../README.md)
