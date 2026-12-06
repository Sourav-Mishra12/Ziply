"""Pure matching helpers for the search and exclusion controls."""
from fnmatch import fnmatchcase


def search_matches(path, query):
    return query.strip().casefold() in path.as_posix().casefold()


def exclusion_matches(path, patterns):
    for pattern in patterns:
        pattern = pattern.strip().replace('\\', '/').rstrip('/').casefold()
        if not pattern:
            continue
        for part in (path, *path.parents):
            if part == part.__class__('.'):
                continue
            candidate = part.as_posix() if '/' in pattern else part.name
            if fnmatchcase(candidate.casefold(), pattern):
                return True
    return False
