"""Small thread-safe LRU of representative inspections and disposable thumbnail bytes."""

from collections import OrderedDict
from pathlib import Path
from threading import Event, Lock

from isc.services.imaging import (
    ImagePreview,
    SourceSignature,
    inspect_image,
    reload_thumbnail,
    source_signature,
)


class PreviewCache:
    def __init__(self, maximum_bytes: int = 32 * 1024 * 1024, preview_edge: int = 240):
        self.maximum_bytes = maximum_bytes
        self.preview_edge = preview_edge
        self._entries: OrderedDict[SourceSignature, ImagePreview] = OrderedDict()
        self._metadata = OrderedDict()
        self._pending = {}
        self._bytes = 0
        self._lock = Lock()

    @property
    def byte_size(self) -> int:
        with self._lock:
            return self._bytes

    def peek(self, signature: SourceSignature | None) -> ImagePreview | None:
        with self._lock:
            if signature in self._entries:
                self._entries.move_to_end(signature)
                return self._entries[signature]
        return None

    def invalidate(self, path: Path):
        with self._lock:
            for signature in list(self._metadata):
                if signature.path == str(path.absolute()):
                    self._metadata.pop(signature)
            for signature in list(self._entries):
                if signature.path == str(path.absolute()):
                    self._bytes -= self._entries.pop(signature).memory_cost

    def clear(self):
        with self._lock:
            self._entries.clear()
            self._metadata.clear()
            self._bytes = 0

    def remember(self, inspection):
        if inspection.status == "ready" and inspection.signature is not None:
            with self._lock:
                self._metadata[inspection.signature] = inspection
                while len(self._metadata) > 4096:
                    self._metadata.popitem(last=False)

    def get(self, path: Path, *, preview=True) -> ImagePreview:
        signature = source_signature(path)
        if signature is None:
            self.invalidate(path)
            return inspect_image(path, preview_edge=self.preview_edge if preview else 0)
        pending_signature = signature
        with self._lock:
            for old in list(self._entries):
                if old.path == signature.path and old != signature:
                    self._bytes -= self._entries.pop(old).memory_cost
            for old in list(self._metadata):
                if old.path == signature.path and old != signature:
                    self._metadata.pop(old)
            cached = self._entries.get(signature)
            known = self._metadata.get(signature)
            if cached is not None:
                self._entries.move_to_end(signature)
                return cached if preview else ImagePreview(cached.inspection)
            if known is not None and not preview:
                self._metadata.move_to_end(signature)
                return ImagePreview(known)
            flight = self._pending.get(signature)
            owner = flight is None
            if owner:
                flight = [Event(), None, None]
                self._pending[signature] = flight
        if not owner:
            flight[0].wait()
            if flight[2] is not None:
                raise flight[2]
            result = flight[1]
            if not preview or result.png or result.inspection.status != "ready":
                return result
            return self.get(path, preview=preview)
        try:
            result = (
                reload_thumbnail(path, known, preview_edge=self.preview_edge)
                if known is not None and preview
                else inspect_image(path, preview_edge=self.preview_edge if preview else 0)
            )
            if result.inspection.status == "ready":
                signature = result.inspection.signature
                with self._lock:
                    self._metadata[signature] = result.inspection
                    self._metadata.move_to_end(signature)
                    while len(self._metadata) > 4096:
                        self._metadata.popitem(last=False)
                    if result.png and result.memory_cost <= self.maximum_bytes:
                        if signature in self._entries:
                            self._bytes -= self._entries.pop(signature).memory_cost
                        self._entries[signature] = result
                        self._bytes += result.memory_cost
                        while self._bytes > self.maximum_bytes:
                            self._bytes -= self._entries.popitem(last=False)[1].memory_cost
            flight[1] = result
            return result
        except Exception as error:
            flight[2] = error
            raise
        finally:
            with self._lock:
                self._pending.pop(pending_signature, None)
                flight[0].set()
