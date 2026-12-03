"""Single-image web acquisition and verified managed originals, independent of Qt."""

import base64
import tempfile
from copy import deepcopy
from dataclasses import dataclass, replace
from email.message import Message
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

from isc.core.models import Asset
from isc.services.assets import AssetError
from isc.services.imaging import inspect_image
from isc.services.managed import import_bytes

MAX_IMPORT_BYTES = 64 * 1024 * 1024


class Cancelled(Exception):
    pass


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled("Cancelled; existing assignment retained")


@dataclass(frozen=True)
class WebInput:
    payload: bytes | None = None
    url: str | None = None
    original_name: str | None = None
    note: str = ""


@dataclass(frozen=True)
class PreparedImport:
    asset: Asset
    inspection: object
    note: str = ""


def download_image(source: WebInput, cancel=None, progress=lambda value, message: None):
    check_cancel(cancel)
    if source.payload is not None:
        if len(source.payload) > MAX_IMPORT_BYTES:
            raise AssetError("Image exceeds the 64 MiB import limit")
        return source.payload, source.original_name or "browser-image", source.url
    url = source.url or ""
    parsed = urlsplit(url)
    if parsed.scheme == "data":
        header, encoded = url.split(",", 1)
        if not header.lower().startswith("data:image/"):
            raise AssetError("Only image data URLs are supported")
        if len(encoded) > MAX_IMPORT_BYTES * 2:
            raise AssetError("Image data URL is too large")
        payload = (
            base64.b64decode(encoded, validate=True)
            if ";base64" in header
            else unquote(encoded).encode("latin1")
        )
        check_cancel(cancel)
        if len(payload) > MAX_IMPORT_BYTES:
            raise AssetError("Image exceeds the 64 MiB import limit")
        return payload, source.original_name or "browser-image", None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
        raise AssetError("Drop an image or an accessible HTTP(S) image URL without credentials")
    name = source.original_name or unquote(Path(parsed.path).name) or "browser-image"
    request = Request(url, headers={"User-Agent": "ISC/0.1", "Accept": "image/*"})
    # No browser cookies or credential-store integration.
    # The timeout bounds cancellation latency.
    with urlopen(request, timeout=5) as response:
        final_url = response.geturl()
        if urlsplit(final_url).scheme not in {"http", "https"}:
            raise AssetError("Download redirected to an unsupported scheme")
        length = int(response.headers.get("Content-Length", 0))
        if length > MAX_IMPORT_BYTES:
            raise AssetError("Image exceeds the 64 MiB import limit")
        header = Message()
        header["content-disposition"] = response.headers.get("Content-Disposition", "")
        name = source.original_name or header.get_filename() or name
        chunks, total = [], 0
        while True:
            check_cancel(cancel)
            chunk = response.read(64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_IMPORT_BYTES:
                raise AssetError("Image exceeds the 64 MiB import limit")
            chunks.append(chunk)
            progress(
                min(95, int(total * 95 / length)) if length else 0, f"Downloaded {total:,} bytes"
            )
    check_cancel(cancel)
    return b"".join(chunks), Path(name.replace("\\", "/")).name, url


def prepare_web_import(
    project, project_file, source, cancel=None, progress=lambda value, message: None
):
    payload, name, url = download_image(source, cancel, progress)
    check_cancel(cancel)
    progress(96, "Inspecting supplied image content")
    with tempfile.TemporaryDirectory(prefix="isc-web-") as temporary:
        path = Path(temporary) / ("content" + Path(name).suffix)
        path.write_bytes(payload)
        inspected = inspect_image(path).inspection
        if inspected.status != "ready":
            raise AssetError(
                "The drop/download is not a usable supported image. " + inspected.message
            )
    check_cancel(cancel)
    candidate = deepcopy(project)
    progress(98, "Storing verified original")
    asset = import_bytes(candidate, project_file, payload, name, provenance_url=url)
    origin = {"original_name": name}
    if url:
        origin["source_url"] = url
    asset = replace(
        asset, known_metadata=inspected.known_metadata(), web_original=True, web_origins=(origin,)
    )
    # Assignment is committed only by the GUI after its generation/assignment freshness checks.
    check_cancel(cancel)
    progress(100, "Original stored; applying assignment")
    return PreparedImport(asset, inspected, source.note)
