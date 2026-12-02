"""Small thread-safe LRU of representative inspections and disposable thumbnail bytes."""

from collections import OrderedDict
from pathlib import Path
from threading import Lock

from isc.services.imaging import ImagePreview, SourceSignature, inspect_image, source_signature


class PreviewCache:
    def __init__(self, maximum_bytes: int = 32 * 1024 * 1024, preview_edge: int = 240):
        self.maximum_bytes = maximum_bytes
        self.preview_edge = preview_edge
        self._entries: OrderedDict[SourceSignature, ImagePreview] = OrderedDict()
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
            for signature in list(self._entries):
                if signature.path == str(path.absolute()):
                    self._bytes -= self._entries.pop(signature).memory_cost

    def clear(self):
        with self._lock:
            self._entries.clear()
            self._bytes = 0

    def get(self, path: Path) -> ImagePreview:
        signature = source_signature(path)
        cached = self.peek(signature)
        if cached is not None:
            return cached
        self.invalidate(path)
        result = inspect_image(path, preview_edge=self.preview_edge)
        if result.inspection.status == "ready" and result.memory_cost <= self.maximum_bytes:
            with self._lock:
                key = result.inspection.signature
                if key in self._entries:
                    self._bytes -= self._entries.pop(key).memory_cost
                self._entries[key] = result
                self._bytes += result.memory_cost
                while self._bytes > self.maximum_bytes:
                    self._bytes -= self._entries.popitem(last=False)[1].memory_cost
        return result
