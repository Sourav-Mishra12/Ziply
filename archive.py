"""Local, selective ZIP creation. No UI dependencies."""
import os
import stat
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, BadZipFile

CHUNK_SIZE = 1024 * 1024

class Cancelled(Exception):
    pass

def check(stop):
    if stop.is_set():
        raise Cancelled()

def linked(path):
    if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
        return True
    # Older Python versions on Windows lack Path.is_junction().
    if os.name == 'nt':
        metadata = path.lstat()
        return getattr(metadata, 'st_reparse_tag', 0) == getattr(stat, 'IO_REPARSE_TAG_MOUNT_POINT', 0xA0000003)
    return False

def scan(root, stop):
    """Return (relative path, is_directory, bytes) records; skip linked entries."""
    root = Path(root).resolve()
    records = []
    skipped = []
    def children(directory):
        check(stop)
        result = []
        with os.scandir(directory) as entries:
            for entry in entries:
                check(stop)
                metadata = entry.stat(follow_symlinks=False)
                mode = metadata.st_mode
                is_link = stat.S_ISLNK(mode) or (
                    os.name == 'nt' and getattr(metadata, 'st_reparse_tag', 0)
                    == getattr(stat, 'IO_REPARSE_TAG_MOUNT_POINT', 0xA0000003)
                )
                result.append((entry.name, metadata, is_link))
        result.sort(key=lambda item: (not stat.S_ISDIR(item[1].st_mode), item[0].casefold(), item[0]))
        return iter(result)

    # Iterative depth-first traversal avoids Python recursion limits.
    stack = [(root, children(root))]
    while stack:
        check(stop)
        directory, entries = stack[-1]
        item = next(entries, None)
        if item is None:
            stack.pop()
            continue
        name, metadata, is_link = item
        path = directory / name
        rel = path.relative_to(root)
        if is_link:
            skipped.append(rel)
        elif stat.S_ISDIR(metadata.st_mode):
            records.append((rel, True, 0))
            stack.append((path, children(path)))
        elif stat.S_ISREG(metadata.st_mode):
            records.append((rel, False, metadata.st_size))
        else:
            skipped.append(rel)
    return records, skipped

def verify_archive(path, expected, stop, progress=lambda *a: None, *, on_progress=lambda *a: None):
    """Stream every member to EOF for CRC validation, reporting actual work."""
    with ZipFile(path, 'r') as archive:
        infos = archive.infolist()
        # ZipFile already indexes names; avoid another list and two sets.
        if len(infos) != len(expected) or len(archive.NameToInfo) != len(expected):
            raise BadZipFile('Archive contents do not match the selection.')
        total = sum(expected.values())
        done = completed = 0
        on_progress(done, total, completed, len(infos), '')
        for info in infos:
            check(stop)
            if info.filename not in expected:
                raise BadZipFile('Archive contents do not match the selection.')
            if info.file_size != expected[info.filename]:
                raise BadZipFile(f'Incorrect archived size: {info.filename}')
            with archive.open(info) as stream:
                while True:
                    check(stop)
                    chunk = stream.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    done += len(chunk)
                    on_progress(done, total, completed, len(infos), info.filename)
            completed += 1
            progress(info.filename)
            on_progress(done, total, completed, len(infos), info.filename)
    check(stop)


def fingerprint(metadata):
    return (metadata.st_dev, metadata.st_ino, metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns)


def same_open_file(path_metadata, handle_metadata):
    # Some Windows Python/filesystem combinations omit file IDs on fstat.
    if not stat.S_ISREG(handle_metadata.st_mode):
        return False
    if (path_metadata.st_size, path_metadata.st_mtime_ns, path_metadata.st_ctime_ns) != (
        handle_metadata.st_size, handle_metadata.st_mtime_ns, handle_metadata.st_ctime_ns
    ):
        return False
    if path_metadata.st_ino and handle_metadata.st_ino:
        if path_metadata.st_ino != handle_metadata.st_ino:
            return False
        if path_metadata.st_dev and handle_metadata.st_dev:
            return path_metadata.st_dev == handle_metadata.st_dev
    return True


def validate_open_file(path, path_before, handle_before, *, windows=None):
    # Windows stat and fstat can report different timestamp precision and IDs.
    # Compare each API with itself, including a fresh handle to the path.
    if windows is None:
        windows = os.name == 'nt'
    if windows:
        if not stat.S_ISREG(handle_before.st_mode) or handle_before.st_size != path_before.st_size:
            return False
        with path.open('rb') as probe:
            if not same_open_file(handle_before, os.fstat(probe.fileno())):
                return False
    elif not same_open_file(path_before, handle_before):
        return False
    return fingerprint(path.stat()) == fingerprint(path_before)


def explain_error(error):
    if isinstance(error, BadZipFile):
        return f'Archive integrity verification failed. No new ZIP was saved.\n{error}'
    if isinstance(error, FileExistsError):
        return f'An output file already exists. Choose another name.\n{error}'
    if isinstance(error, PermissionError):
        return f'Access denied or file locked. Check permissions and close applications using the file.\n{error}'
    if isinstance(error, FileNotFoundError):
        return f'A file or folder is missing. Refresh the source and try again.\n{error}'
    if isinstance(error, OSError) and error.errno == 28:
        return 'Not enough free disk space. Choose another destination or free up space.'
    return str(error) or type(error).__name__


def create_archive(root, destination, records, level, stop, progress=lambda *a: None, *, on_verify=lambda: None, on_verify_progress=lambda *a: None):
    root = Path(root).resolve()
    destination = Path(destination)
    destination = destination.parent.resolve() / destination.name
    if not root.is_dir() or not root.name:
        raise ValueError('Choose an existing folder, not a drive root.')
    if destination.suffix.lower() != '.zip' or destination.is_relative_to(root):
        raise ValueError('Choose a .zip destination outside the source folder.')
    if os.path.lexists(destination):
        raise FileExistsError('Destination already exists. Choose a different name.')
    if level not in (1, 6, 9):
        raise ValueError("Invalid compression level.")
    if not destination.parent.is_dir():
        raise FileNotFoundError(str(destination.parent))
    if not isinstance(records, (list, tuple)):
        prepared = []
        for record in records:
            check(stop)
            prepared.append(record)
        records = prepared
    if not records:
        raise ValueError('Select at least one item.')
    total = sum(size for _, is_dir, size in records if not is_dir)
    count = len(records)
    done = files = completed = 0
    def validated(rel):
        if rel.anchor or '..' in rel.parts or not rel.parts:
            raise ValueError(f'Invalid path: {rel}')
        p = root
        for part in rel.parts:
            p = p / part
            if linked(p):
                raise ValueError(f'Linked path: {rel}')
        return p
    check(stop)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.ziply-') as temp:
        pending = Path(temp) / 'archive.zip'
        expected = {root.name + "/": 0}
        buffer = bytearray(CHUNK_SIZE)
        view = memoryview(buffer)
        with ZipFile(pending, 'w', ZIP_DEFLATED, compresslevel=level, strict_timestamps=False) as z:
            z.write(root, root.name)
            seen = set()
            for rel, is_dir, size in records:
                check(stop)
                rel = Path(rel)
                if rel in seen:
                    raise ValueError(f'Duplicate entry: {rel}')
                seen.add(rel)
                p = validated(rel)
                member = (Path(root.name) / rel).as_posix()
                before = p.stat()
                if is_dir:
                    if not stat.S_ISDIR(before.st_mode):
                        raise OSError(f'Folder changed: {rel}')
                    z.write(p, member)
                    expected[member + "/"] = 0
                    completed += 1
                    progress(done, total, completed, count, str(rel))
                    continue
                if not stat.S_ISREG(before.st_mode) or before.st_size != size:
                    raise OSError(f'File changed; rescan: {rel}')
                info = ZipInfo.from_file(p, member, strict_timestamps=False)
                info.compress_type = ZIP_DEFLATED
                if hasattr(info, 'compress_level'):
                    info.compress_level = level
                else:
                    info._compresslevel = level
                read = 0
                with p.open('rb') as src, z.open(info, 'w', force_zip64=True) as dst:
                    handle_before = os.fstat(src.fileno())
                    if not validate_open_file(p, before, handle_before):
                        raise OSError(f"File replaced before compression: {rel}")
                    while True:
                        check(stop)
                        length = src.readinto(buffer)
                        if not length:
                            break
                        dst.write(view[:length])
                        read += length
                        done += length
                        progress(done, total, completed, count, str(rel))
                    if fingerprint(os.fstat(src.fileno())) != fingerprint(handle_before):
                        raise OSError(f"File changed during compression: {rel}")
                after = p.stat()
                if read != size or fingerprint(before) != fingerprint(after):
                    raise OSError(f'File changed during compression: {rel}')
                expected[member] = size
                files += 1
                completed += 1
                progress(done, total, completed, count, str(rel))
        check(stop)
        on_verify()
        verify_archive(pending, expected, stop, on_progress=on_verify_progress)
        check(stop)
        compressed = pending.stat().st_size
        if os.name == 'nt':
            pending.rename(destination)
        else:
            os.link(pending, destination)
    return files, total, compressed
