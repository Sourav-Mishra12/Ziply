"""A bounded latest-value mailbox for worker progress updates."""
from threading import Lock

class LatestProgress:
    def __init__(self):
        self._lock = Lock()
        self._value = None

    def put(self, value):
        with self._lock:
            self._value = value

    def take(self):
        with self._lock:
            value = self._value
            self._value = None
            return value


def percentage(done, total, files, count):
    # A unit per member ensures empty files and directories contribute work.
    return min(100.0, 100 * (done + files) / max(1, total + count))
