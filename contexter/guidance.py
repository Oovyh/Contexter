"""Offline help and presentation labels. Internal status and mode names stay stable."""

PREFERENCES = {
    "open_folder": (
        "Open export folder automatically",
        True,
        "Show the verified ZIP in Explorer so you can drag it into a chat.",
    ),
    "copy_zip": (
        "Copy ZIP to clipboard after export",
        False,
        "Replace your clipboard with the ZIP even when you use Create ZIP.",
    ),
    "confirmation": (
        "Show export confirmation",
        True,
        "Show the file name, size and quick actions after verification.",
    ),
    "include_report": (
        "Include original AI report",
        True,
        "Share the complete edited text as AI_REPORT.md. Review private paths and credentials first.",
    ),
    "smart": (
        "Smart Size Management",
        True,
        "Check the actual ZIP size and review changes before excluding files.",
    ),
    "automatic": (
        "Allow automatic exclusion of low-priority files",
        True,
        "Propose removing low-priority files when over budget. You confirm every proposal.",
    ),
    "tooltips": (
        "Show helpful tooltips",
        True,
        "Pause over a control or reach it with Tab to see a tip.",
    ),
    "explanations": (
        "Show contextual explanations",
        True,
        "Display short instructions beside the controls they explain.",
    ),
    "guidance": (
        "Show first-time guidance",
        True,
        "Show the quick start until skipped or completed. Reopen it from Help at any time.",
    ),
}
STATUS = {
    "Found": ("Found", "Check the path and preview the contents before sharing."),
    "Missing": (
        "Missing",
        "The file could not be located. Choose Resolve to find it manually.",
    ),
    "Ambiguous": (
        "Multiple Matches",
        "More than one file matches this reference. Choose Resolve to pick the correct file before exporting.",
    ),
    "Excluded": (
        "Not Included",
        "A safety check or project rule blocked this path. Choose Details to see why.",
    ),
    "Modified": (
        "Modified",
        "This file changed. Export uses the current copy on disk.",
    ),
    "New": (
        "New File",
        "This file is new to the comparison. Check it for private content.",
    ),
    "Deleted": ("Deleted", "The file no longer exists here and cannot be exported."),
}
COMPARISONS = [
    ("All Git changes", "Include new files and edits, both staged and unstaged."),
    ("New files (untracked)", "Find files Git has not started tracking."),
    ("Unstaged changes", "Find edits you have not added to the next Git commit."),
    ("Staged changes", "Find files marked for the next Git commit."),
    ("Since last commit (HEAD)", "Compare tracked files with the latest Git commit."),
    (
        "Since a Git commit",
        "Enter a commit ID to compare tracked files with that revision.",
    ),
    (
        "Since checkpoint",
        "Compare sizes and dates with your last saved checkpoint. Unchanged dates can hide edits.",
    ),
    (
        "Modified in last 24 hours",
        "Check dates on disk. This cannot detect deletions or edits with preserved dates.",
    ),
]
TIPS = {
    "Copy sharing message": "Copy text to accompany the attachment. Copy ZIP copies the file itself.",
    "Size optimization strategy": "Relevance first favors duplicates and backups. Largest savings first ranks by compressed bytes. Preserve media skips automatic media exclusions.",
    "Maximum ZIP Size": "Type a custom number of decimal MB or select a preset. 1 MB = 1,000,000 bytes.",
    "Safety margin": "Reserve this percentage of the limit for headroom. Set to zero for the exact limit.",
    "Optimize Export": "Verify and write only the included files. Original files stay unchanged.",
    "Restore File": "Keep this file for this export.",
    "Always Include": "Protect this path from size exclusions in this project. Selection and safety rules still apply.",
    "Exclude for size": "Leave this file out of this ZIP only.",
    "Export full": "Include all selected files even if the ZIP exceeds the limit.",
    "Split into ZIPs": "Include all selected files across independent ZIPs. A file cannot span parts.",
    "Review Excluded Files": "Show size exclusions only. Safety rules cannot be overridden here.",
    "Increase limit": "Change the maximum for this export only.",
    "Cancel": "Stop the export and discard temporary files.",
    "From AI Report": "Find project files named in a coding assistant’s message.",
    "Recent File Changes": "Find files that have been created or modified in your project.",
    "History": "Reopen or copy one of your last 100 exports.",
    "Settings": "Change appearance, export behavior, help and project rules.",
    "?": "Read offline help for this screen or reopen the quick start (F1).",
    "Skip": "Dismiss the quick start. You can reopen it from Help.",
    "Quick start": "Show the four steps again in From AI Report.",
    "Close": "Return to the main window.",
    "Dismiss": "Hide this confirmation. Last ZIP keeps the sharing actions.",
    "Choose folder": "Choose the local folder containing your project files (Ctrl+O).",
    "Recent projects": "Switch to a previously used folder and its saved settings.",
    "AI Report": "Paste a message containing file names or paths. No text is sent online.",
    "Paste": "Replace the report with text from your clipboard (Ctrl+Shift+V).",
    "Clear": "Erase the report and its search results. Files on disk stay untouched.",
    "Find Files": "Find the files mentioned in your AI report inside your selected project folder (Ctrl+Enter).",
    "Save checkpoint": "Save file sizes and dates now so you can find later changes. This is not a backup.",
    "Comparison": "Choose how far back to look. Git options require a Git project.",
    "Commit hash": "Paste the ID of an earlier Git commit to compare against it.",
    "Find changes": "List files that changed since the selected point (Ctrl+Enter).",
    "Search files…": "Filter paths without changing your selection (Ctrl+F).",
    "Filter by status": "Show only the chosen group. Hidden checked files still export.",
    "Add files": "Choose local files manually or drag them into the list.",
    "Select all": "Check all visible files that can be exported.",
    "Deselect all": "Uncheck visible files. Hidden selections are kept.",
    "Review": "Choose a row to see its available action.",
    "Preview": "Read the first 64 KB without running the file.",
    "Resolve": "Choose the intended file for this reference.",
    "Expand": "List files in this folder. Check the ones you want to share.",
    "Details": "Learn why the file was skipped or review an outside file.",
    "Location": "Show this file in its folder.",
    "Remove": "Remove this row from the list only. The original file stays on disk.",
    "Last ZIP": "Drag, copy or locate your most recent archive.",
    "Create ZIP": "Save and verify the checked files in a ZIP using your export settings (Ctrl+E).",
    "Pack && Copy": "Create a ZIP containing your selected files and copy it to your clipboard (Ctrl+Shift+C).",
    "Copy ZIP": "Copy the file itself for pasting into Explorer or a compatible app.",
    "Copy path": "Copy the full file location as text for a file picker.",
    "Open folder": "Show the ZIP in its export folder.",
    "Clear history": "Forget this list without deleting any ZIP files.",
    "Export history": "Choose an archive to copy it or double-click to locate it.",
    "Appearance": "Choose a theme or follow your Windows colors.",
    "Project name": "Set the name used in future ZIP file names.",
    "Export folder": "Set the full path where new ZIPs will be saved.",
    "Browse": "Pick a destination for this project’s ZIPs.",
    "Exclusion patterns": "Skip matching files or folders. Use *.log to skip log files.",
    "Restore defaults": "Replace the rules below with the original exclusions. Save to apply.",
    "Save project settings": "Apply the name, folder and rules. This clears both file lists.",
}
CONTEXT = [
    "From AI Report · Choose a folder, paste a report and press Find Files. Double-click a row to review it.",
    "Recent File Changes · Pick a comparison and click Find changes. Without Git, try the last 24 hours or save a checkpoint before editing.",
    "History · Select a previous export to copy or locate it. Clearing history keeps the ZIPs on disk.",
    "Settings · Appearance, export behavior and help save immediately. Use Save project settings for names, folders and exclusion rules.",
]
HELP = [
    (
        "What is Contexter?",
        "It collects files from your computer into one ZIP for sharing. It works offline.",
    ),
    (
        "How do I use it?",
        "Select your project folder. Paste your AI report. Find and review your files. Export your ZIP. You can also use Add files or Recent File Changes.",
    ),
    (
        "How do I export files?",
        "Check the files you want, including any hidden by filters. Create ZIP saves them. Pack & Copy also copies the ZIP. Last ZIP brings back sharing options.",
    ),
    (
        "How do I attach a ZIP to an AI assistant?",
        "Drag the ZIP from Explorer into ChatGPT, Claude, Gemini or another compatible chat. Or use its attachment button and paste the copied path in the file picker. Some chats do not accept ZIPs.",
    ),
    (
        "What is a project folder?",
        "The folder containing the files your assistant edits. Choose the top folder of that project, not your whole drive.",
    ),
    (
        "What is an AI report?",
        "The message from your coding assistant describing its edits. File paths like src/main.py work best.",
    ),
    (
        "What are recent file changes?",
        "New, edited or deleted files compared with Git history, a saved list of sizes and dates, or the last day. Git tracks versions. ZIPs always use current files on disk.",
    ),
    (
        "What do the file statuses mean?",
        "Found, New File and Modified can be checked. Expand a folder to choose files inside. Deleted files are gone. Not Included means a rule or safety check skipped the item.",
    ),
    (
        "What happens when a file is missing?",
        "It stays out of the ZIP. Check your project folder or select the row and use Resolve to locate it.",
    ),
    (
        "What happens when multiple files match?",
        "Multiple Matches means several paths fit. Choose Resolve and pick one, or leave them out.",
    ),
    (
        "What files are excluded and why?",
        "Default rules skip common secrets, dependencies and generated files. Linked folders and files are blocked. Files outside your project need individual approval.",
    ),
    (
        "How does size optimization work?",
        "Local rules use paths, references, file types and duplicate hashes. They cannot understand your content. Low-priority files may be proposed for removal. Review each exclusion. Missing context can affect the answer. Right-click a file to protect it. Split keeps whole files and repeats the report and inventory.",
    ),
    (
        "Sharing the report",
        "Edit the report before scanning. Check for private paths, credentials and other sensitive text. Copy ZIP puts a file on the clipboard. Copy sharing message replaces it with text, so attach the ZIP first.",
    ),
    (
        "Privacy and security",
        "Nothing uploads automatically. Check files for secrets. The manifest lists paths, including skipped entries. Including AI_REPORT.md shares the entire message. Clipboard contents may be visible to other apps.",
    ),
]
