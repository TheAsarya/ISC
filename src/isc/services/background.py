"""Optional local U2-NetP inference. No automatic download on preview/export."""

import hashlib
import io
import os
import tempfile
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from urllib.request import urlopen

from isc.services.web_import import Cancelled, check_cancel

MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
MODEL_MD5 = "8e83ca70e441ab06c318d82300c84806"
MODEL_DESCRIPTION = "U2-NetP (~4.7 MB), Apache-2.0; local CPU inference, rembg (MIT)."


def model_path():
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return base / "ISC" / "models" / "u2netp.onnx"


class BackgroundUnavailable(ValueError):
    pass


def verified_model(path):
    if not path.is_file():
        raise BackgroundUnavailable(
            f"Remove background needs U2-NetP at {path}. Use Prepare model, or disable removal."
        )
    if path.stat().st_size > 8 * 1024 * 1024:
        raise BackgroundUnavailable("Unexpected background model size; prepare it again")
    if hashlib.md5(path.read_bytes()).hexdigest() != MODEL_MD5:
        raise BackgroundUnavailable(
            "Background model checksum is invalid; prepare it again or disable removal"
        )
    return path


def download_model(cancel=None, progress=lambda value, message: None):
    """Called only after GUI disclosure/approval, never by inference."""
    check_cancel(cancel)
    target = model_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".u2netp-", dir=target.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as stream, urlopen(MODEL_URL, timeout=10) as response:
            size = int(response.headers.get("Content-Length", 0))
            total = 0
            while chunk := response.read(64 * 1024):
                check_cancel(cancel)
                total += len(chunk)
                if total > 8 * 1024 * 1024:
                    raise ValueError("Unexpected model size; download cancelled")
                stream.write(chunk)
                progress(min(99, int(total * 100 / size)) if size else 0, "Downloading U2-NetP")
        check_cancel(cancel)
        verified_model(temporary)
        os.replace(temporary, target)
        return str(target)
    finally:
        temporary.unlink(missing_ok=True)


class BackgroundRemover:
    def __init__(self, budget=32 * 1024 * 1024):
        self.lock = Lock()
        self.session = None
        self.cache = OrderedDict()
        self.budget = budget

    def remove(self, image, cancel=None, progress=lambda value, message: None):
        from PIL import Image, ImageChops

        check_cancel(cancel)
        try:
            import onnxruntime as ort
            from rembg.sessions.u2netp import U2netpSession
        except (ImportError, OSError) as error:
            raise BackgroundUnavailable(
                "Remove background is unavailable. Install ISC's background-removal extra "
                "(uv sync --extra desktop --extra imaging --extra background-removal), "
                f"and the Windows Visual C++ runtime, or disable removal. {error}"
            ) from error
        path = verified_model(model_path())
        # Compressed results only; the oriented full-resolution input is released by caller.
        key = (image.size, hashlib.sha256(image.tobytes()).digest(), path.stat().st_mtime_ns)
        while not self.lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            check_cancel(cancel)
            if key in self.cache:
                self.cache.move_to_end(key)
                return Image.open(io.BytesIO(self.cache[key])).convert("RGBA")
            if self.session is None:

                class LocalSession(U2netpSession):
                    @classmethod
                    def download_models(cls, *args, **kwargs):
                        return str(path)  # Deliberately prevents rembg's automatic download.

                options = ort.SessionOptions()
                options.intra_op_num_threads = 2
                options.inter_op_num_threads = 1
                self.session = LocalSession("u2netp", options, providers=["CPUExecutionProvider"])
            progress(20, "Removing background locally (CPU)")
            mask = self.session.predict(image)[0]
            check_cancel(cancel)  # A running ONNX kernel is not interruptible.
            result = image.convert("RGBA")
            result.putalpha(ImageChops.multiply(result.getchannel("A"), mask.convert("L")))
            output = io.BytesIO()
            result.info.clear()
            result.save(output, "PNG")
            payload = output.getvalue()
            if len(payload) <= self.budget:
                self.cache[key] = payload
                while len(self.cache) > 8 or sum(map(len, self.cache.values())) > self.budget:
                    self.cache.popitem(last=False)
            return result
        except Cancelled:
            raise
        except Exception as error:
            raise BackgroundUnavailable(
                f"Remove background failed; disable removal to continue without it: {error}"
            ) from error
        finally:
            self.lock.release()


REMOVER = BackgroundRemover()
