# Distribution — v0.9.0

## Builder (Windows)
Use Python 3.11 or 3.12 with Tcl/Tk, and install Inno Setup 6 from https://jrsoftware.org/isinfo.php. Use 64-bit Python for a 64-bit application build. Internet access is needed for build dependencies. From the repository in PowerShell:

```powershell
.\Build-Installer.bat
```

The script runs the regression suite, builds an onedir PyInstaller bundle (including Tk drag-and-drop and CustomTkinter resources), then compiles `release\Ziply-Setup-0.9.0.exe`. Alternatively run `.\Build-EXE.bat` for a portable directory. Do not distribute just the executable from that directory. End users need neither Python nor internet for installation/use.

The installer uses current-user scope, defaults to LocalAppData, creates a Start menu shortcut, offers desktop and Explorer shortcuts as optional tasks, and registers an uninstaller. The existing source context-menu integration uses the same registry verb; remove it before installing to avoid replacing it. On Windows 11 the verb can appear under Show more options. To change previously installed optional tasks, uninstall first and reinstall with desired choices. Uninstall does not intentionally remove user-created archives; save archives outside the installation directory. Keep the installation directory dedicated to Ziply.

## Release gate (manual, not yet performed)
- Build and install on Windows; test on a clean machine without Python.
- Verify folder browsing, drag-and-drop, search, archive contents, cancellation, Unicode paths and Explorer launch.
- Verify Start menu and optional desktop shortcut, uninstall and confirm installed shortcuts and opted-in registry verb disappear; confirm user archives survive.
- Test upgrade/reinstall after closing Ziply. Test without selecting optional tasks.
- Sign the final binaries if a signing certificate is available. Unsigned downloads may trigger SmartScreen; do not instruct users to disable security protections.
- Generate SHA-256 with `Get-FileHash .\release\Ziply-Setup-0.9.0.exe -Algorithm SHA256` and publish alongside the verified installer.

This package is source and build configuration only. Windows compilation, installer behavior and clean-machine testing are pending. Dependency ranges are not a reproducible lockfile. The current UI and archive engine are unchanged.
