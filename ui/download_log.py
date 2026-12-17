"""
Remembers which exams were already downloaded, without touching the database.

The models are frozen for now, so the "new / downloaded on ..." information
lives in a small JSON file next to the database (DATA_DIR/downloads.json).
A file lock keeps the gunicorn workers from overwriting each other.

When the models can change again, replace this module with a
`downloaded_at = models.DateTimeField(null=True, blank=True)` on RawExam.
"""

import fcntl
import json
import logging
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

LOG_PATH = settings.DATA_DIR / "downloads.json"
LOCK_PATH = settings.DATA_DIR / "downloads.lock"


@contextmanager
def _locked(exclusive):
    with open(LOCK_PATH, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _read():
    try:
        with open(LOG_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.exception("Download log %s is unreadable; starting a new one", LOG_PATH)
        return {}


def load():
    """Return {uuid_str: aware datetime} for every exam downloaded so far."""
    with _locked(exclusive=False):
        raw = _read()
    out = {}
    for key, value in raw.items():
        try:
            out[key] = datetime.fromisoformat(value)
        except (TypeError, ValueError):
            continue
    return out


def mark(uuids):
    """Record now as the download time of each exam that has none yet."""
    now = timezone.now().isoformat()
    with _locked(exclusive=True):
        data = _read()
        changed = False
        for uid in uuids:
            key = str(uid)
            if key not in data:
                data[key] = now
                changed = True
        if not changed:
            return
        fd, tmp = tempfile.mkstemp(dir=settings.DATA_DIR, prefix=".downloads-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, LOG_PATH)
