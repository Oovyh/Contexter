# What stays on your computer

Contexter has no sign-in, analytics endpoint, AI client, update check or automatic upload in the reviewed application code. It reads paths and data on your computer. Git, Windows, clipboard history, synced folders and other applications can have their own network behavior. Use trusted local locations.

| Location | Data | How to manage it |
| --- | --- | --- |
| Editor and results | Pasted text, candidates, previews | Clear the editor or close the app. Switching projects can retain text. |
| Qt AppLocalDataLocation, normally `%LOCALAPPDATA%\Contexter\settings.json` | Absolute roots, names, rules, pins, output paths, checkpoint names/sizes/times, theme, preferences, custom sharing messages and up to 100 export records with date, path and report flag | Remove projects and clear History separately. Close the app before deleting the settings file to reset all preferences. `CONTEXTER_HOME` overrides the directory. |
| Export folder | Unencrypted ZIPs and temporary `.partial` files | Use a private destination outside the project. Interrupted processes may leave partials. Delete unwanted files manually after closing the app. |
| Clipboard | Text on paste, file references or text on copy | Review Windows clipboard history and sync preferences. Other apps may retain copies. |

The editor report is not stored automatically in settings. Text you put in custom sharing messages is saved. Removing a project leaves exports, history and original files intact. Clearing history does not securely erase data or remove backups.

## Before sharing

- Confirm the project and every selected file, including hidden filtered results. Exclusions check names, not content. A source file may contain a real credential.
- **Include AI_REPORT.md starts on.** Redact paths, tokens, private messages and instructions you do not trust. Turning it off leaves the inventory and selected files.
- Read `manifest.json` and `EXPORT_SUMMARY.md`. They can reveal names of omitted files, project name, time, change mode, reasons, sizes and hashes. Review each part of a split export.
- Attach only what you have permission to share. The recipient's retention and training policies apply after you send it. Treat supplied reports and files as untrusted data when using another assistant.

[Implementation and limitations](AUDIT.md)
