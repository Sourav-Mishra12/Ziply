import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from context_menu import KEY, command_for, install, remove
from main import parse_args


def test_command_quotes_paths(tmp_path):
    project = tmp_path / 'My project & files'
    exe = project / '.venv' / 'Scripts' / 'pythonw.exe'
    assert command_for(project, exe) == f'"{exe}" "{project / "main.py"}" "%1"'
    assert command_for(project, exe, True) == f'"{exe}" "%1"'


def test_optional_folder():
    assert parse_args([]).folder is None
    assert parse_args([r'C:\My files\测试']).folder == r'C:\My files\测试'


def test_install_requires_runtime(tmp_path, monkeypatch):
    registry = MagicMock()
    monkeypatch.setitem(sys.modules, 'winreg', registry)
    with pytest.raises(FileNotFoundError):
        install(tmp_path)
    registry.CreateKey.assert_not_called()


def test_install_only_current_user(tmp_path, monkeypatch):
    exe = tmp_path / '.venv' / 'Scripts' / 'pythonw.exe'
    exe.parent.mkdir(parents=True)
    exe.touch()
    (tmp_path / 'main.py').touch()
    registry = MagicMock()
    monkeypatch.setitem(sys.modules, 'winreg', registry)
    install(tmp_path)
    assert [call.args for call in registry.CreateKey.call_args_list] == [
        (registry.HKEY_CURRENT_USER, KEY),
        (registry.HKEY_CURRENT_USER, KEY + r'\command')]
    assert registry.SetValueEx.call_args.args[-1] == command_for(tmp_path, exe)


def test_remove_is_idempotent(monkeypatch):
    registry = MagicMock()
    registry.DeleteKey.side_effect = FileNotFoundError
    monkeypatch.setitem(sys.modules, 'winreg', registry)
    remove()
    assert [call.args for call in registry.DeleteKey.call_args_list] == [
        (registry.HKEY_CURRENT_USER, KEY + r'\command'),
        (registry.HKEY_CURRENT_USER, KEY)]


def test_install_standalone_bundle(tmp_path, monkeypatch):
    exe = tmp_path / 'dist' / 'Ziply' / 'Ziply.exe'
    exe.parent.mkdir(parents=True)
    exe.touch()
    registry = MagicMock()
    monkeypatch.setitem(sys.modules, 'winreg', registry)
    install(tmp_path, standalone=True)
    assert registry.SetValueEx.call_args.args[-1] == f'"{exe}" "%1"'
