from collections import deque
from datetime import datetime, timedelta, timezone
from math import ceil
from threading import Lock


class BackupSchedule:
    def __init__(self):
        self._lock = Lock()
        self._password = None
        self.interval = None
        self.last_backup_at = None
        self.next_at = None
        self.successes = self.failures = 0
        self.history = deque(maxlen=100)

    @property
    def enabled(self):
        return self.next_at is not None

    def start(self, seconds, password, *, now=None):
        if type(seconds) is not int or seconds < 15:
            raise ValueError("Invalid backup interval")
        if not isinstance(password, str) or not 16 <= len(password) <= 1024:
            raise ValueError("Invalid backup password length")
        with self._lock:
            self.interval = timedelta(seconds=seconds)
            self._password = password
            self.next_at = (now or datetime.now(timezone.utc)) + self.interval

    def stop(self):
        with self._lock:
            self.next_at = self._password = None

    def countdown(self, now=None):
        if self.enabled:
            return max(0, ceil((self.next_at - (now or datetime.now(timezone.utc))).total_seconds()))
        return None

    def tick(self, recovery, *, now=None):
        if not self._lock.acquire(blocking=False):
            return None
        try:
            current = now or datetime.now(timezone.utc)
            if not self.enabled or current < self.next_at or recovery.active_incident:
                return None
            result = None
            try:
                result = recovery.create_backup(self._password)
                self.successes += 1
                self.last_backup_at = current
            except (OSError, RuntimeError, ValueError, UnicodeError):
                self.failures += 1
            self.history.appendleft({
                "Deneme (UTC)": current.isoformat(),
                "Durum": "Başarılı" if result is not None else "Başarısız",
                "Yedek ID": result["backup_id"] if result is not None else None,
            })
            self.next_at = (now or datetime.now(timezone.utc)) + self.interval
            return result
        finally:
            self._lock.release()

