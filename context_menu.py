"""Opt-in, per-user Windows Explorer integration."""
import argparse
import os
from pathlib import Path
import sys

KEY = r'Software\Classes\Directory\shell\Ziply.OpenFolder'
LABEL = 'Open with Ziply'


def command_for(project: Path, executable: Path, standalone: bool = False) -> str:
    # Windows filenames cannot contain double quotes. Quote each argument to
    # preserve spaces and shell metacharacters; no cmd.exe is involved.
    for path in (project, executable):
        if '"' in str(path):
            raise ValueError('Invalid path containing a quotation mark.')
    if standalone:
        return f'"{executable}" "%1"'
    return f'"{executable}" "{project / "main.py"}" "%1"'


def install(project: Path, standalone: bool = False) -> None:
    import winreg
    executable = (project / 'dist' / 'Ziply' / 'Ziply.exe' if standalone
                  else project / '.venv' / 'Scripts' / 'pythonw.exe')
    if not executable.is_file() or (not standalone and not (project / 'main.py').is_file()):
        raise FileNotFoundError('Run Ziply first, or build the EXE before using --exe.')
    command = command_for(project, executable, standalone)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as key:
        winreg.SetValueEx(key, '', 0, winreg.REG_SZ, LABEL)
        winreg.SetValueEx(key, 'MultiSelectModel', 0, winreg.REG_SZ, 'Single')
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY + r'\command') as key:
        winreg.SetValueEx(key, '', 0, winreg.REG_SZ, command)


def remove() -> None:
    import winreg
    # Remove only our own verb, never the surrounding shell keys.
    for name in (KEY + r'\command', KEY):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, name)
        except FileNotFoundError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'remove'])
    parser.add_argument('--exe', action='store_true', help='Register dist/Ziply/Ziply.exe instead of source launcher')
    args = parser.parse_args()
    if os.name != 'nt':
        print('This integration is available only on Windows.', file=sys.stderr)
        return 1
    try:
        if args.action == 'install':
            install(Path(__file__).resolve().parent, args.exe)
            print('Installed Open with Ziply for your Windows account.')
        else:
            remove()
            print('Removed Open with Ziply from your Windows account.')
    except (OSError, ValueError) as error:
        print(f'Context menu update failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
