"""One cooperative CPU inference gate shared by optional heavyweight stages."""

from contextlib import contextmanager
from threading import Lock

from isc.services.web_import import check_cancel

_GATE = Lock()


@contextmanager
def inference_gate(cancel=None):
    while not _GATE.acquire(timeout=0.1):
        check_cancel(cancel)
    try:
        check_cancel(cancel)
        yield
    finally:
        _GATE.release()
