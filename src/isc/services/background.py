"""Explicit preparation and shared local mask lifecycle; never implicit network I/O."""

import hashlib
import io
import os
import tempfile
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from urllib.request import urlopen

from isc.core.processing import DEFAULT_BACKGROUND_MODEL
from isc.services.background_models import MODELS, create_session, dependencies, infer_mask
from isc.services.inference import inference_gate
from isc.services.web_import import Cancelled, check_cancel


class BackgroundUnavailable(ValueError):
    pass


def descriptor(model_id):
    try:
        return MODELS[model_id]
    except KeyError as error:
        raise BackgroundUnavailable(f"Unknown background model: {model_id}") from error


def model_path(model_id=DEFAULT_BACKGROUND_MODEL):
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return base / "ISC" / "models" / descriptor(model_id).filename


_VERIFIED = OrderedDict()
_VERIFY_LOCK = Lock()


def fingerprint(path):
    stat = path.stat()
    return (str(path.resolve()), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino)


def verified_model(path, model_id=DEFAULT_BACKGROUND_MODEL, cancel=None):
    model = descriptor(model_id)
    try:
        identity = fingerprint(path)
        with _VERIFY_LOCK:
            if _VERIFIED.get((model_id, identity)) == model.checksum:
                return identity
        if identity[1] != model.size:
            raise BackgroundUnavailable(
                f"{model.label} model size/checksum is invalid; Prepare model again"
            )
        digest = hashlib.new(model.algorithm)
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                check_cancel(cancel)
                digest.update(chunk)
        if digest.hexdigest() != model.checksum or fingerprint(path) != identity:
            raise BackgroundUnavailable(
                f"{model.label} checksum is invalid or file changed; Prepare model again"
            )
        check_cancel(cancel)
        with _VERIFY_LOCK:
            _VERIFIED[(model_id, identity)] = model.checksum
            while len(_VERIFIED) > 8:
                _VERIFIED.popitem(last=False)
        return identity
    except OSError as error:
        raise BackgroundUnavailable(
            f"{model.label} unavailable at {path}. Use Prepare model, or disable removal: {error}"
        ) from error


def download_model(
    cancel=None,
    progress=lambda value, message: None,
    model_id=DEFAULT_BACKGROUND_MODEL,
    force=False,
):
    """Only called after disclosure/consent. Stream verification; preserve old file on failure."""
    check_cancel(cancel)
    model = descriptor(model_id)
    target = model_path(model_id)
    if not force:
        try:
            verified_model(target, model_id, cancel)
            progress(100, f"{model.label}: Already installed and ready")
            return str(target)
        except BackgroundUnavailable:
            pass
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{model.id}-", dir=target.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as stream, urlopen(model.url, timeout=10) as response:
            total = 0
            while chunk := response.read(64 * 1024):
                check_cancel(cancel)
                total += len(chunk)
                if total > model.size:
                    raise BackgroundUnavailable(f"{model.label}: unexpected model download size")
                stream.write(chunk)
                progress(min(99, int(total * 100 / model.size)), f"Downloading {model.label}")
            stream.flush()
            os.fsync(stream.fileno())
        check_cancel(cancel)
        verified_model(temporary, model_id, cancel)
        check_cancel(cancel)
        os.replace(temporary, target)
        return str(target)
    except Cancelled:
        raise
    except Exception as error:
        raise BackgroundUnavailable(f"{model.label} preparation failed: {error}") from error
    finally:
        temporary.unlink(missing_ok=True)


class BackgroundRemover:
    def __init__(self, budget=32 * 1024 * 1024):
        self.lock = Lock()
        self.session = None
        self.session_key = None
        self.cache = OrderedDict()
        self.budget = budget

    def remove(
        self,
        image,
        cancel=None,
        progress=lambda value, message: None,
        model_id=DEFAULT_BACKGROUND_MODEL,
    ):
        from PIL import Image, ImageChops

        check_cancel(cancel)
        model = descriptor(model_id)
        while not self.lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            check_cancel(cancel)
            if self.session_key and self.session_key[0] != model_id:
                self.session = None
                self.session_key = None
            try:
                dependencies(model_id)
            except (ImportError, OSError) as error:
                raise BackgroundUnavailable(
                    f"{model.label} unavailable. Install ISC's background-removal extra "
                    "(uv sync --extra desktop --extra imaging --extra background-removal) "
                    f"and Windows Visual C++ runtime, or disable removal. {error}"
                ) from error
            path = model_path(model_id)
            identity = verified_model(path, model_id, cancel)
            session_key = (model_id, identity, model.checksum, model.revision)
            # Release the previous heavyweight model before creating another one.
            if self.session_key != session_key:
                self.session = None
                self.session_key = None
            rgba = image.convert("RGBA")
            key = (session_key, rgba.size, hashlib.sha256(rgba.tobytes()).digest())
            check_cancel(cancel)
            if key in self.cache:
                self.cache.move_to_end(key)
                result = Image.open(io.BytesIO(self.cache[key])).convert("RGBA")
                check_cancel(cancel)
                return result
            with inference_gate(cancel):
                if self.session is None:
                    progress(-1, f"Loading {model.label} (CPU)")
                    self.session = create_session(model, path)
                    self.session_key = session_key
                check_cancel(cancel)
                progress(-1, f"Removing background with {model.label} (CPU)")
                mask = infer_mask(model, self.session, rgba)
            # Complete shared inference/cache even if this consumer cancelled. Other
            # queued consumers can reuse it; cancellation only stops this downstream recipe.
            if fingerprint(path) != identity:
                self.session = None
                self.session_key = None
                raise BackgroundUnavailable(f"{model.label} file changed during inference; retry")
            rgba.putalpha(ImageChops.multiply(rgba.getchannel("A"), mask))
            output = io.BytesIO()
            rgba.info.clear()
            rgba.save(output, "PNG")
            payload = output.getvalue()
            if len(payload) <= self.budget:
                self.cache[key] = payload
                while len(self.cache) > 8 or sum(map(len, self.cache.values())) > self.budget:
                    self.cache.popitem(last=False)
            check_cancel(cancel)
            return rgba
        except Cancelled:
            raise
        except Exception as error:
            self.session = None
            self.session_key = None
            raise BackgroundUnavailable(
                f"{model.label} removal failed; prepare the model or disable removal: {error}"
            ) from error
        finally:
            self.lock.release()


REMOVER = BackgroundRemover()
