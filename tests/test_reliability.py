import errno
from pathlib import Path
from threading import Event
from zipfile import ZipFile, BadZipFile, ZIP_STORED
from unittest.mock import patch
import pytest
from archive import scan, create_archive, verify_archive, explain_error, Cancelled

@pytest.fixture
def source(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    (root / 'data.txt').write_bytes(b'hello world')
    return root, tmp_path / 'out.zip', scan(root, Event())[0]

def test_crc_corruption(tmp_path):
    p = tmp_path / 'bad.zip'
    with ZipFile(p, 'w', ZIP_STORED) as z:
        z.writestr('data', b'unique payload')
    p.write_bytes(p.read_bytes().replace(b'unique payload', b'broken payload'))
    with pytest.raises(BadZipFile):
        verify_archive(p, {'data': 14}, Event())

def test_member_mismatch(tmp_path):
    p = tmp_path / 'wrong.zip'
    with ZipFile(p, 'w') as z:
        z.writestr('wrong', b'x')
    with pytest.raises(BadZipFile):
        verify_archive(p, {'right': 1}, Event())

def test_size_mismatch(tmp_path):
    p = tmp_path / 'wrong.zip'
    with ZipFile(p, 'w') as z:
        z.writestr('data', b'x')
    with pytest.raises(BadZipFile):
        verify_archive(p, {'data': 2}, Event())

def test_verification_failure_cleanup(source):
    root, out, records = source
    with patch('archive.verify_archive', side_effect=BadZipFile('corrupt')):
        with pytest.raises(BadZipFile):
            create_archive(root, out, records, 6, Event())
    assert not out.exists()
    assert not list(out.parent.glob('.ziply-*'))

def test_cancel_verification(source):
    root, out, records = source
    stop = Event()
    with pytest.raises(Cancelled):
        create_archive(root, out, records, 6, stop, on_verify=stop.set)
    assert not out.exists()
    assert not list(out.parent.glob('.ziply-*'))

def test_same_size_edit(source):
    root, out, records = source
    def edit(*args):
        (root / 'data.txt').write_bytes(b'other world')
    with pytest.raises(OSError):
        create_archive(root, out, records, 6, Event(), edit)
    assert not out.exists()

def test_read_permission_error(source):
    root, out, records = source
    with patch.object(Path, 'open', side_effect=PermissionError('locked')):
        with pytest.raises(PermissionError):
            create_archive(root, out, records, 6, Event())
    assert not out.exists()
    assert not list(out.parent.glob('.ziply-*'))

@pytest.mark.parametrize('error, phrase', [(OSError(errno.ENOSPC, 'full'), 'disk space'), (PermissionError('locked'), 'Access denied'), (FileNotFoundError('missing'), 'missing'), (FileExistsError('exists'), 'already exists'), (BadZipFile('bad'), 'integrity')])
def test_error_message(error, phrase):
    assert phrase in explain_error(error)
