"""Fetch reel cover images and store tiny JPEG previews."""

from __future__ import annotations

import io
import re
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from . import browser

LIST_SIZE = (48, 72)
PREVIEW_MAX = (360, 640)
PREVIEW_BOX = (280, 420)
JPEG_QUALITY = 72
MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)
SAFE_CODE = re.compile(r"[A-Za-z0-9_-]+")


class ThumbnailFailed(RuntimeError):
    """A cover image could not be downloaded or processed."""


def preview_path(shortcode: str) -> Path:
    return browser.THUMBNAIL_DIR / f"{_safe_code(shortcode)}.jpg"


def list_path(shortcode: str) -> Path:
    return browser.THUMBNAIL_DIR / "list" / f"{_safe_code(shortcode)}.jpg"


def has(shortcode: str) -> bool:
    try:
        return preview_path(shortcode).is_file()
    except ThumbnailFailed:
        return False


def fetch(
    record: dict[str, Any],
    cookiefile: Path | None = None,
) -> Path:
    """Download only the cover image, then write compressed preview files."""
    shortcode = _safe_code(str(record.get("shortcode") or ""))
    target = preview_path(shortcode)
    if target.is_file():
        ensure_small(shortcode)
        return target

    thumbnail_url = record.get("thumbnail_url")
    if isinstance(thumbnail_url, str) and thumbnail_url.startswith("https://"):
        try:
            data = _download(thumbnail_url)
            return _save_bytes(data, shortcode)
        except Exception:
            pass

    return _fetch_with_ytdlp(record, shortcode, cookiefile)


def ensure_small(shortcode: str) -> None:
    """Create the list-sized image from an existing preview if needed."""
    small = list_path(shortcode)
    if small.is_file():
        return
    preview = preview_path(shortcode)
    if not preview.is_file():
        return
    try:
        with Image.open(preview) as image:
            _write_images(image, shortcode)
    except Exception:
        pass


def _fetch_with_ytdlp(
    record: dict[str, Any],
    shortcode: str,
    cookiefile: Path | None,
) -> Path:
    try:
        import yt_dlp
    except ImportError as exc:
        raise ThumbnailFailed("yt-dlp is not installed.") from exc

    url = str(record.get("url") or f"https://www.instagram.com/reel/{shortcode}/")
    options: dict[str, object] = {
        "skip_download": True,
        "writethumbnail": True,
        "noplaylist": True,
        "restrictfilenames": True,
        "overwrites": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
    }
    if cookiefile is not None and Path(cookiefile).exists():
        options["cookiefile"] = str(cookiefile)

    with tempfile.TemporaryDirectory(prefix="sugar-thumb-") as tmp:
        tmp_dir = Path(tmp)
        options["outtmpl"] = {"default": str(tmp_dir / "%(id)s.%(ext)s")}
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
        except yt_dlp.utils.DownloadError as exc:
            raise ThumbnailFailed(str(exc)) from exc

        images = sorted(
            path
            for path in tmp_dir.iterdir()
            if path.suffix.lower() in IMAGE_EXTENSIONS
        )
        if images:
            with Image.open(images[0]) as image:
                return _write_images(image, shortcode)

    if isinstance(info, dict):
        fallback = info.get("thumbnail")
        if isinstance(fallback, str) and fallback.startswith("https://"):
            data = _download(fallback)
            return _save_bytes(data, shortcode)

    raise ThumbnailFailed("yt-dlp did not return a cover image.")


def _download(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Referer": "https://www.instagram.com/",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        data = response.read(MAX_IMAGE_BYTES + 1)
    if not data:
        raise ThumbnailFailed("Instagram returned an empty image.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ThumbnailFailed("Instagram returned an unexpectedly large image.")
    return data


def _save_bytes(data: bytes, shortcode: str) -> Path:
    try:
        with Image.open(io.BytesIO(data)) as image:
            return _write_images(image, shortcode)
    except Exception as exc:
        raise ThumbnailFailed(f"Could not read the cover image: {exc}") from exc


def _write_images(image: Image.Image, shortcode: str) -> Path:
    image = ImageOps.exif_transpose(image)
    if image.mode != "RGB":
        image = image.convert("RGB")

    preview = image.copy()
    preview.thumbnail(PREVIEW_MAX, Image.Resampling.LANCZOS)
    target = preview_path(shortcode)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    preview.save(
        tmp,
        "JPEG",
        quality=JPEG_QUALITY,
        optimize=True,
        progressive=True,
    )
    tmp.replace(target)

    small = ImageOps.fit(
        image,
        LIST_SIZE,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.35),
    )
    small_target = list_path(shortcode)
    small_target.parent.mkdir(parents=True, exist_ok=True)
    small_tmp = small_target.with_name(small_target.name + ".tmp")
    small.save(small_tmp, "JPEG", quality=80, optimize=True)
    small_tmp.replace(small_target)
    return target


def _safe_code(value: str) -> str:
    if not SAFE_CODE.fullmatch(value):
        raise ThumbnailFailed(f"Invalid shortcode: {value!r}")
    return value
