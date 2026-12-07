"""Optional Real-ESRGAN x4plus CPU service; no Qt, torch or automatic downloads.

Tiling/prepadding follow Real-ESRGAN's BSD-3-Clause implementation, with context trimming.
Alpha uses Pillow LANCZOS independently of RGB inference; see THIRD_PARTY_NOTICES.md.
"""

import hashlib
import io
import os
import tempfile
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from urllib.request import urlopen

from isc.core.processing import (
    DEFAULT_UPSCALE_MODEL,
    UPSCALE_SCALES,
    upscale_dimensions,
    upscale_problem,
)
from isc.services.background import fingerprint
from isc.services.inference import inference_gate
from isc.services.web_import import Cancelled, check_cancel


@dataclass(frozen=True)
class Model:
    id: str
    label: str
    filename: str
    url: str | None
    checksum: str
    size: int
    revision: str
    scale: int = UPSCALE_SCALES[DEFAULT_UPSCALE_MODEL]
    input_name: str = "input"
    output_name: str = "output"
    checkpoint_url: str = (
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
    )
    terms: str = "Real-ESRGAN BSD-3-Clause; BasicSR Apache-2.0; see third-party notices"


MODELS = {
    DEFAULT_UPSCALE_MODEL: Model(
        DEFAULT_UPSCALE_MODEL,
        "Real-ESRGAN x4plus (ONNX CPU)",
        "realesrgan-x4plus-othytenk-fp32.onnx",
        "https://huggingface.co/othytenk/realesrgan-x4plus/resolve/"
        "b20f3321199c8f4fd0a681642adcd3af86609c05/realesrgan_x4plus.onnx",
        "ec90f9f71386729be0d7ffb324ac4c61a55f3539c8e7ff42ab57984952005ce9",
        67051650,
        "othytenk-b20f332-fp32-op17-rgb-reflect10-tile128-context32-alpha-lanczos-v1",
        terms="othytenk FP32 export / Real-ESRGAN BSD-3-Clause; see third-party notices",
    )
}
TILE = 128
CONTEXT = 32
PREPAD = 10


class UpscaleUnavailable(ValueError):
    pass


def descriptor(model_id=DEFAULT_UPSCALE_MODEL):
    try:
        return MODELS[model_id]
    except KeyError as error:
        raise UpscaleUnavailable(f"Unknown AI upscale model: {model_id}") from error


def model_path(model_id=DEFAULT_UPSCALE_MODEL):
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return base / "ISC" / "models" / descriptor(model_id).filename


_VERIFIED = OrderedDict()
_VERIFY_LOCK = Lock()


def verified_model(path, model_id=DEFAULT_UPSCALE_MODEL, cancel=None):
    model = descriptor(model_id)
    try:
        identity = fingerprint(path)
        check_cancel(cancel)
        with _VERIFY_LOCK:
            if _VERIFIED.get((model_id, identity)) == model.checksum:
                return identity
        if identity[1] != model.size:
            raise UpscaleUnavailable(
                f"{model.label}: wrong artifact size; install the verified ONNX file"
            )
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                check_cancel(cancel)
                digest.update(chunk)
        if digest.hexdigest() != model.checksum or fingerprint(path) != identity:
            raise UpscaleUnavailable(f"{model.label}: artifact checksum mismatch or changed file")
        check_cancel(cancel)
        with _VERIFY_LOCK:
            _VERIFIED[(model_id, identity)] = model.checksum
            while len(_VERIFIED) > 8:
                _VERIFIED.popitem(last=False)
        return identity
    except OSError as error:
        raise UpscaleUnavailable(
            f"{model.label} not available at {path}; prepare it or disable AI upscale: {error}"
        ) from error


def prepare_model(
    source=None,
    *,
    cancel=None,
    progress=lambda value, message: None,
    model_id=DEFAULT_UPSCALE_MODEL,
    force=False,
):
    """Explicit pinned download/local installation only; reuse a valid installed artifact."""
    model, target = descriptor(model_id), model_path(model_id)
    check_cancel(cancel)
    if not force:
        try:
            verified_model(target, model_id, cancel)
            progress(100, f"{model.label}: Already installed and ready")
            return str(target)
        except UpscaleUnavailable:
            pass
    if source is None and model.url is None:
        raise UpscaleUnavailable(
            "Hosted ONNX is not configured. Choose the verified local ONNX file; "
            "runtime conversion is not supported."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{model.id}-", dir=target.parent)
    temporary = Path(temporary)
    try:
        with (
            os.fdopen(fd, "wb") as output,
            (
                Path(source).open("rb") if source is not None else urlopen(model.url, timeout=10)
            ) as input_stream,
        ):
            total = 0
            while chunk := input_stream.read(64 * 1024):
                check_cancel(cancel)
                total += len(chunk)
                if total > model.size:
                    raise UpscaleUnavailable(
                        "Unexpected model size; install the pinned x4plus artifact"
                    )
                output.write(chunk)
                progress(min(99, total * 100 // model.size), f"Preparing {model.label}")
            output.flush()
            os.fsync(output.fileno())
        verified_model(temporary, model_id, cancel)
        check_cancel(cancel)
        os.replace(temporary, target)
        return str(target)
    except Cancelled:
        raise
    except Exception as error:
        raise UpscaleUnavailable(f"{model.label} preparation failed: {error}") from error
    finally:
        temporary.unlink(missing_ok=True)


def available_memory():
    if os.name == "nt":
        import ctypes

        class Memory(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong)
                for name in (
                    "total",
                    "available",
                    "page_total",
                    "page_available",
                    "virtual_total",
                    "virtual_available",
                    "extended",
                )
            ]

        state = Memory()
        state.length = ctypes.sizeof(state)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
            return state.available
    else:
        try:
            return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        except (ValueError, OSError, AttributeError):
            pass
    return None


def resource_estimate(width, height):
    if problem := upscale_problem(width, height):
        raise UpscaleUnavailable(problem)
    w, h = upscale_dimensions(width, height)
    output_pixels = w * h
    estimate = output_pixels * 16 + (TILE + CONTEXT * 2) ** 2 * 256 * 4 * 16 + 96 * 1024 * 1024
    free = available_memory()
    if free is not None and estimate > free * 0.7:
        raise UpscaleUnavailable(
            f"AI upscale needs approximately {estimate // (1024 * 1024)} MiB working headroom. "
            "Close other operations, use a smaller source or disable AI upscale."
        )
    return estimate


def create_session(model, path):
    try:
        import onnxruntime as ort
    except (ImportError, OSError) as error:
        raise UpscaleUnavailable(
            "Install ISC's super-resolution extra and Windows Visual C++ runtime, "
            "or disable AI upscale"
        ) from error
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    inputs, outputs = session.get_inputs(), session.get_outputs()
    if (
        len(inputs) != 1
        or len(outputs) != 1
        or inputs[0].name != model.input_name
        or outputs[0].name != model.output_name
        or inputs[0].type != "tensor(float)"
        or outputs[0].type != "tensor(float)"
        or len(inputs[0].shape) != 4
        or len(outputs[0].shape) != 4
        or inputs[0].shape[1] != 3
        or outputs[0].shape[1] != 3
        or any(
            value != 1 and not isinstance(value, str)
            for value in (inputs[0].shape[0], outputs[0].shape[0])
        )
    ):
        raise UpscaleUnavailable("Unexpected pinned x4plus graph tensor contract")
    return session


def infer_tiled(
    image,
    session,
    model,
    *,
    cancel=None,
    progress=lambda value, message: None,
    tile=TILE,
    context=CONTEXT,
):
    """RGB [0,1] NCHW; reflect right/bottom prepad; output clipping/rint match upstream.

    Small dimensions use repeated reflection (constant for size one) rather than upstream's
    failing torch reflect pad when prepad >= dimension. Alpha is independently resampled.
    """
    import numpy as np
    from PIL import Image

    check_cancel(cancel)
    width, height = image.size
    resource_estimate(width, height)
    if tile < 1 or tile > TILE or context < 0 or context > CONTEXT:
        raise UpscaleUnavailable("Inference tile/context exceed bounded runtime limits")
    rgba = image.convert("RGBA")
    rgb = np.asarray(rgba.convert("RGB"))
    padded = np.pad(rgb, ((0, PREPAD), (0, PREPAD), (0, 0)), mode="reflect")
    result = Image.new("RGB", (width * 4, height * 4))
    total = ((width + tile - 1) // tile) * ((height + tile - 1) // tile)
    done = 0
    for y in range(0, height, tile):
        for x in range(0, width, tile):
            check_cancel(cancel)
            right, bottom = min(x + tile, width), min(y + tile, height)
            left_pad, top_pad = max(x - context, 0), max(y - context, 0)
            right_pad, bottom_pad = (
                min(right + context, width + PREPAD),
                min(bottom + context, height + PREPAD),
            )
            values = np.ascontiguousarray(
                (
                    padded[top_pad:bottom_pad, left_pad:right_pad].astype(np.float32)
                    / np.float32(255)
                ).transpose(2, 0, 1)[None]
            )
            progress(
                done * 100 // total, f"AI upscaling: tile {done + 1}/{total} ({model.label}, CPU)"
            )
            output = session.run([model.output_name], {model.input_name: values})[0]
            expected = (1, 3, (bottom_pad - top_pad) * 4, (right_pad - left_pad) * 4)
            if output.shape != expected or not np.isfinite(output).all():
                raise UpscaleUnavailable(
                    f"Unexpected x4plus tile output: {output.shape}; expected {expected}"
                )
            sx, sy = (x - left_pad) * 4, (y - top_pad) * 4
            core = output[0, :, sy : sy + (bottom - y) * 4, sx : sx + (right - x) * 4]
            pixels = np.rint(np.clip(core.transpose(1, 2, 0), 0, 1) * np.float32(255)).astype(
                np.uint8
            )
            result.paste(Image.fromarray(pixels), (x * 4, y * 4))
            done += 1
            check_cancel(cancel)
    result.putalpha(rgba.getchannel("A").resize(result.size, Image.Resampling.LANCZOS))
    check_cancel(cancel)
    progress(100, f"AI upscaling complete: {result.width}×{result.height}")
    return result


class SuperResolver:
    def __init__(self, budget=32 * 1024 * 1024):
        self.lock = Lock()
        self.session = None
        self.session_key = None
        self.cache = OrderedDict()
        self.budget = budget

    def upscale(
        self,
        image,
        cancel=None,
        progress=lambda value, message: None,
        model_id=DEFAULT_UPSCALE_MODEL,
    ):
        from PIL import Image

        check_cancel(cancel)
        resource_estimate(*image.size)
        while not self.lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            model = descriptor(model_id)
            identity = verified_model(model_path(model_id), model_id, cancel)
            session_key = (model_id, identity, model.checksum, model.revision)
            if self.session_key != session_key:
                self.session = None
                self.session_key = None
            rgba = image.convert("RGBA")
            key = (
                session_key,
                rgba.size,
                hashlib.sha256(rgba.tobytes()).digest(),
                TILE,
                CONTEXT,
                PREPAD,
            )
            # Explicit operations require dependencies even with cached pixels.
            try:
                import numpy  # noqa: F401
                import onnxruntime  # noqa: F401
            except (ImportError, OSError) as error:
                raise UpscaleUnavailable(
                    "Install ISC's super-resolution extra or disable AI upscale"
                ) from error
            if key in self.cache:
                self.cache.move_to_end(key)
                result = Image.open(io.BytesIO(self.cache[key])).convert("RGBA")
                check_cancel(cancel)
                return result
            with inference_gate(cancel):
                if self.session is None:
                    progress(-1, f"Loading {model.label} (CPU)")
                    self.session = create_session(model, model_path(model_id))
                    self.session_key = session_key
                result = infer_tiled(rgba, self.session, model, cancel=cancel, progress=progress)
            if fingerprint(model_path(model_id)) != identity:
                raise UpscaleUnavailable("AI model changed during inference; prepare and retry")
            output = io.BytesIO()
            result.save(output, "PNG")
            payload = output.getvalue()
            if len(payload) <= self.budget:
                self.cache[key] = payload
                while len(self.cache) > 4 or sum(map(len, self.cache.values())) > self.budget:
                    self.cache.popitem(last=False)
            check_cancel(cancel)
            return result
        except Cancelled:
            raise
        except Exception as error:
            self.session = None
            self.session_key = None
            raise UpscaleUnavailable(
                "AI upscaling failed; prepare the model, reduce the source size or "
                f"disable AI upscale: {error}"
            ) from error
        finally:
            self.lock.release()


@dataclass
class ExecutionOptions:
    """Machine preference and operation-local consent; never serialized in projects."""

    mode: str = "auto"
    confirm_cpu: object = None
    cpu_approved: bool = False
    fallback_reason: str = ""

    def __post_init__(self):
        if self.mode not in {"auto", "vulkan", "cpu"}:
            raise ValueError(f"Unknown upscale execution preference: {self.mode}")


_FAILURES = {}


def selection(execution=None):
    """Cheap, stat-only selection for cache display. Device testing is explicit work."""
    from isc.services import vulkan

    execution = execution or ExecutionOptions()
    if execution.mode == "auto" and execution.fallback_reason:
        return "cpu", execution.fallback_reason
    if execution.mode == "cpu" or execution.cpu_approved:
        return (
            "cpu",
            "CPU fallback explicitly approved" if execution.cpu_approved else "CPU selected",
        )
    try:
        key = vulkan.identity()
        failed = _FAILURES.get(key[:3])
        if execution.mode == "auto" and failed and time.monotonic() - failed[0] < 60:
            return "cpu", failed[1]
        return "vulkan", "Official Vulkan GPU 0 selected"
    except vulkan.VulkanUnavailable as error:
        return ("cpu" if execution.mode == "auto" else "vulkan"), str(error)


def backend_key(model_id=DEFAULT_UPSCALE_MODEL, execution=None, *, backend=None):
    from isc.services import vulkan

    backend = backend or selection(execution)[0]
    try:
        if backend == "vulkan":
            return vulkan.identity()
        model = descriptor(model_id)
        return ("cpu", model.revision, model.checksum, fingerprint(model_path(model_id)))
    except (OSError, vulkan.VulkanUnavailable):
        return None


def check_resources(width, height, execution=None, *, source_size=None):
    from isc.services import vulkan

    if selection(execution)[0] == "vulkan":
        estimate = vulkan.resource_check(width, height)
    else:
        estimate = resource_estimate(width, height)
    # Cropping reduces neural work, but orientation/decoding still needs original buffers.
    if source_size is not None:
        estimate += source_size[0] * source_size[1] * 12
        free = available_memory()
        if free is not None and estimate > free * 0.7:
            raise UpscaleUnavailable(
                "Insufficient memory for oriented source plus AI working allocation; "
                "use a smaller source or close other operations"
            )


class AcceleratedResolver:
    """Only official Vulkan and existing ONNX CPU, with one bounded intermediate cache."""

    def __init__(self):
        self.cpu = SuperResolver()
        self.lock = Lock()
        self.cache = OrderedDict()
        self.budget = 32 * 1024 * 1024

    def upscale(
        self,
        image,
        cancel=None,
        progress=lambda value, message: None,
        model_id=DEFAULT_UPSCALE_MODEL,
        *,
        execution=None,
    ):
        from PIL import Image

        from isc.services import vulkan

        execution = execution or ExecutionOptions()
        descriptor(model_id)  # Only the existing stable x4plus identity is supported.
        check_cancel(cancel)
        backend, reason = selection(execution)
        while not self.lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            if backend == "vulkan":
                try:
                    vulkan.identity(verify=True, cancel=cancel)
                    key = (
                        backend_key(model_id, backend="vulkan"),
                        image.size,
                        hashlib.sha256(image.convert("RGBA").tobytes()).digest(),
                    )
                    if key in self.cache:
                        result = Image.open(io.BytesIO(self.cache[key])).convert("RGBA")
                        self.cache.move_to_end(key)
                        check_cancel(cancel)
                        notice = "Vulkan cached intermediate · " + str(key[0][-1])
                    else:
                        progress(-1, "AI upscaling · Vulkan · official x4plus · GPU 0")
                        with inference_gate(cancel):
                            result = vulkan.upscale(image, cancel, progress)
                        key = (backend_key(model_id, backend="vulkan"), image.size, key[2])
                        payload = io.BytesIO()
                        result.save(payload, "PNG")
                        if len(payload.getvalue()) <= self.budget:
                            self.cache[key] = payload.getvalue()
                            while (
                                len(self.cache) > 4
                                or sum(map(len, self.cache.values())) > self.budget
                            ):
                                self.cache.popitem(last=False)
                        notice = "Vulkan · " + str(key[0][-1])
                    result.info["isc_upscale_key"] = key[0]
                    result.info["isc_upscale_notice"] = notice
                    progress(100, notice)
                    return result
                except Cancelled:
                    raise
                except Exception as error:
                    reason = f"Vulkan unavailable: {error}"
                    token = backend_key(model_id, backend="vulkan")
                    if token:
                        _FAILURES[token[:3]] = (time.monotonic(), reason)
                        while len(_FAILURES) > 8:
                            _FAILURES.pop(next(iter(_FAILURES)))
                    check_cancel(cancel)
                    execution.fallback_reason = reason
                    if execution.mode == "vulkan" and not execution.cpu_approved:
                        if execution.confirm_cpu is None or not execution.confirm_cpu(
                            reason, cancel
                        ):
                            check_cancel(cancel)
                            raise UpscaleUnavailable(
                                reason + "; choose CPU or disable AI upscale"
                            ) from error
                        check_cancel(cancel)
                        execution.cpu_approved = True
            notice = ("CPU · " + reason) if execution.mode != "cpu" else "ONNX CPU selected"
            progress(-1, notice.splitlines()[0][:240])
            result = self.cpu.upscale(image, cancel, progress, model_id)
            result.info["isc_upscale_key"] = backend_key(model_id, backend="cpu")
            result.info["isc_upscale_notice"] = notice
            progress(100, notice.splitlines()[0][:240])
            return result
        finally:
            self.lock.release()


UPSCALER = AcceleratedResolver()
