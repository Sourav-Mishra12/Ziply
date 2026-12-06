from threading import Event
from pathlib import Path
from zipfile import ZipFile
import pytest
from archive import create_archive, scan, Cancelled, CHUNK_SIZE
from progress import LatestProgress, percentage


def test_mailbox_bounded():
    mailbox = LatestProgress()
    for i in range(100000):
        mailbox.put(i)
    assert mailbox.take() == 99999
    assert mailbox.take() is None


def test_percentage_empty_members():
    assert percentage(0, 0, 1, 2) == 50
    assert percentage(0, 0, 2, 2) == 100
    assert percentage(0, 0, 0, 0) == 0


def test_large_file_and_verification_progress(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    payload = b'abc' * (CHUNK_SIZE + 3)
    (root / 'large').write_bytes(payload)
    (root / 'empty').touch()
    (root / 'dir').mkdir()
    records, _ = scan(root, Event())
    compression, verification = [], []
    output = tmp_path / 'out.zip'
    create_archive(root, output, iter(records), 1, Event(), lambda *a: compression.append(a), on_verify_progress=lambda *a: verification.append(a))
    for updates in (compression, verification):
        assert updates[-1][0] == len(payload)
        assert updates[-1][2] == updates[-1][3]
        values = [percentage(*a[:4]) for a in updates]
        assert values == sorted(values)
        assert values[-1] == 100
    with ZipFile(output) as z:
        assert z.read('source/large') == payload
        assert z.testzip() is None


def test_cancel_mid_verification(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    (root / 'file').write_bytes(b'a' * (CHUNK_SIZE * 3))
    stop = Event()
    records, _ = scan(root, stop)
    def cancel(done, *args):
        if done >= CHUNK_SIZE:
            stop.set()
    output = tmp_path / 'out.zip'
    with pytest.raises(Cancelled):
        create_archive(root, output, records, 1, stop, on_verify_progress=cancel)
    assert not output.exists()
    assert not list(tmp_path.glob('.ziply-*'))
