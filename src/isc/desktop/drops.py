"""Interpret the actual Qt MIME payload without assuming webpage URLs are originals."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from isc.services.assets import AssetError
from isc.services.web_import import WebInput


class ImageSources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img":
            values = dict(attrs)
            if values.get("src"):
                self.sources.append(values["src"])


def _mime_text(mime, name):
    raw = bytes(mime.data(name))
    return raw.decode("utf-16-le" if b"\x00" in raw else "utf-8", errors="replace").strip(
        "\x00\r\n "
    )


def interpret_drop(mime):
    formats = mime.formats()
    urls = mime.urls() if mime.hasUrls() else []
    promises = any("FileGroupDescriptor" in fmt for fmt in formats)
    parser = ImageSources()
    if mime.hasHtml():
        parser.feed(mime.html())
    sources = list(dict.fromkeys(parser.sources))
    # Shell/file managers also advertise descriptors. A descriptor alone does not
    # make a supplied local URL a browser's temporary file promise.
    browser = any("moz-file-promise" in fmt for fmt in formats) or (
        promises
        and (
            any(url.scheme().lower() in {"http", "https", "data"} for url in urls)
            or any(urlsplit(url).scheme in {"http", "https", "data"} for url in sources)
        )
    )
    name = None
    for fmt in formats:
        if "FileGroupDescriptor" in fmt:
            raw = bytes(mime.data(fmt))
            if len(raw) >= 4 and int.from_bytes(raw[:4], "little") > 1:
                raise AssetError("Drop exactly one image; multiple virtual files are ambiguous")
            if len(raw) >= 76:
                filename = raw[76:596] if "DescriptorW" in fmt else raw[76:336]
                name = (
                    filename.decode(
                        "utf-16-le" if "DescriptorW" in fmt else "utf-8", errors="replace"
                    ).split("\x00")[0]
                    or None
                )
                break
    locals_ = [url for url in urls if url.isLocalFile()]
    if locals_ and not browser:
        if len(urls) != 1:
            raise AssetError("Drop exactly one image; multiple or mixed local files are ambiguous")
        return Path(locals_[0].toLocalFile())
    if len(sources) > 1:
        raise AssetError("Drop contains multiple image sources; drop one image")
    provenance = next((url for url in sources if urlsplit(url).scheme in {"http", "https"}), None)
    promised = (
        _mime_text(mime, "application/x-moz-file-promise-url")
        if mime.hasFormat("application/x-moz-file-promise-url")
        else ""
    )
    if not provenance and urlsplit(promised).scheme in {"http", "https"}:
        provenance = promised
    # Windows browser file promises are not dependable local files. Their content/source
    # must become managed bytes even when Qt also presents a synthetic file:// URL.
    encoded = [
        bytes(mime.data(fmt))
        for fmt in formats
        if (fmt.startswith("image/") or 'value="FileContents"' in fmt) and bytes(mime.data(fmt))
    ]
    if encoded:
        if len(set(encoded)) != 1:
            raise AssetError("Drop contains different encoded images; choose one image")
        return WebInput(payload=encoded[0], url=provenance, original_name=name)
    if len(sources) == 1:
        if urlsplit(sources[0]).scheme not in {"http", "https", "data"}:
            raise AssetError("The browser supplied an inaccessible/relative image source")
        return WebInput(url=sources[0], original_name=name)
    if provenance:
        return WebInput(url=provenance, original_name=name)
    remote = list(dict.fromkeys(url.toString() for url in urls if not url.isLocalFile()))
    if not remote:
        for fmt in ("text/x-moz-url-data", "text/x-moz-url"):
            if mime.hasFormat(fmt):
                remote = [_mime_text(mime, fmt).splitlines()[0].strip()]
                break
    if not remote and mime.hasText():
        text = mime.text().strip()
        if urlsplit(text).scheme in {"http", "https", "data"}:
            remote = [text]
    if len(remote) > 1:
        raise AssetError("Drop contains multiple URLs without an unambiguous image source")
    if remote:
        return WebInput(url=remote[0], original_name=name)
    png_format = 'application/x-qt-windows-mime;value="PNG"'
    if mime.hasFormat(png_format) and bytes(mime.data(png_format)):
        return WebInput(
            payload=bytes(mime.data(png_format)), original_name=name or "browser-image.png"
        )
    if mime.hasImage():
        image = mime.imageData()
        if not isinstance(image, QImage) or image.isNull():
            raise AssetError("Browser image data is unreadable")
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buffer, "PNG"):
            raise AssetError("Could not retain the supplied image data")
        return WebInput(
            payload=bytes(buffer.data()),
            original_name=name or "browser-image.png",
            note="Browser supplied decoded pixels only; retained as PNG, "
            "original encoding unavailable",
        )
    raise AssetError("Drop one local image, encoded image data or an accessible image URL")
