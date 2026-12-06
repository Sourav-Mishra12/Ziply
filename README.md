# Ziply — Pack what matters

Version 0.9.0. Selectively create standard ZIP archives locally.

## Windows quick start
1. Extract the entire project folder.
2. Install Python 3.10+ from python.org if needed (include Tcl/Tk and the Python launcher or PATH option).
3. Double-click Run-Ziply.bat. First launch needs internet to install tkinterdnd2 and CustomTkinter into a local virtual environment. Subsequent launches can work offline.
4. Drop or browse for a folder, expand folder arrows, and click item labels to toggle selection. Space also toggles the focused item. Partial selection uses a mixed checkbox.
5. Choose compression and Create ZIP. Select an unused output filename outside the source folder.

Use Refresh after changing source files; this resets selection. Search matches relative paths and only changes visibility, not selection. Select all, clear selection and folder checkboxes apply to the entire folder, including hidden search results. Quick exclude accepts one case-insensitive wildcard, name or relative path per line (e.g. *.tmp, node_modules, reports/drafts). Exclusions deselect matching items and descendants; they are not persistent rules. You may reselect excluded items manually. All archive data remains local. Existing archives are not overwritten, including when another process creates the destination during compression. Cancellation is cooperative; once the final publication starts the archive may finish successfully.

## Build a standalone Windows executable
On Windows, run `Build-EXE.bat` from PowerShell using ` .\Build-EXE.bat`. It creates a virtual environment if needed, installs build dependencies, runs tests and builds `dist/Ziply/Ziply.exe`. Keep the entire `dist/Ziply` directory together. See DISTRIBUTION.md for installer instructions. No Windows executable is included in this source release.

## Development
Run `python -m pip install -r requirements.txt` and `python main.py` in an activated virtual environment. Tests: `python -m pip install pytest` then `python -m pytest -q`.

## MVP boundaries
One source folder at a time; nested selection, size preview, three compression levels, progress, cancellation and output-folder shortcut. No extraction or encryption. Search and wildcard exclusion are available. Links and junctions are skipped with a warning. Unreadable folders stop scanning rather than silently omit contents. Empty subfolders are supported, but an entirely empty source folder cannot be packaged through the current UI. File-tree rendering is batched and single-item selection updates only affected rows. All file records remain in memory; bulk selection and search can still pause on very large trees. Cancellation is not available during final tree rendering. Source files should not be edited during compression; ordinary size/time changes are detected but this is not a filesystem snapshot or hardened protection against concurrent malicious path changes. Non-Windows publication needs hard-link support. Windows UI and EXE build require local validation.

## Archive integrity (0.5.0)
Before publishing, Ziply reopens the temporary archive, compares member names and sizes with the selection, and streams every member to validate its CRC. Verification can be cancelled. This adds a second read/decompression pass and can increase processing time, especially for large archives. Files are checked for ordinary metadata changes during compression, but changes before opening that preserve size may not be detected. This is not a cryptographic authenticity check or a filesystem snapshot. On permission errors, missing files, disk-full errors or failed verification, the operation fails rather than silently skipping selected files. Locked-file and disk-full error paths have simulated tests; actual Windows behavior needs local testing. Abrupt process termination can leave a temporary folder; normal exceptions and cancellation clean it up.

## Memory and progress (0.6.0)
Compression reuses a 1 MiB input buffer. The worker prepares selected entries off the UI thread and avoids copying an already materialized list. Progress uses a single-slot mailbox rather than an accumulating queue. Compression and CRC verification each occupy half the overall progress bar, with byte and member completion tracked independently; this is an estimate of work, not elapsed time. The bar reaches 100% only after publication. The status shows the current phase and its percentage. Directory-only and zero-byte selections contribute member work. Verification remains mandatory. The full tree, selection records and ZIP member index are still held in memory. No Windows speed or memory benchmark has been performed.

## Windows Explorer integration (0.7.0)
Run Ziply once, close it, then double-click Install-Context-Menu.bat. Right-click a single folder and choose **Open with Ziply** (on Windows 11, look under **Show more options**). The folder is loaded into the usual selection screen; no archive is created automatically. No administrator privileges are required. Registration is opt-in and stored under HKCU for the current account. Run Remove-Context-Menu.bat before moving or deleting the project; reinstall after moving it. You can also run `.\Install-Context-Menu.bat --exe` after building dist/Ziply/Ziply.exe to register the executable instead. For source installations the menu uses the existing virtual environment's pythonw.exe, without a console or dependency installation. The normal launcher remains available; it accepts an optional quoted folder path. Actual Explorer integration has not been tested on Windows.
