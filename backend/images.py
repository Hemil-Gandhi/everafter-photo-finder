"""Image decoding, EXIF handling, resizing and safe JP/HEIC support."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

import config

try:  # HEIC/HEIF, if the wheel is present
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # pragma: no cover - depends on optional native decoder
    pillow_heif = None

Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS


class ImageProblem(ValueError):
    """A file that cannot be safely decoded as a photo."""


def _flatten_alpha(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    ):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def decode_image(data: bytes) -> Image.Image:
    if not data:
        raise ImageProblem("The image is empty.")
    try:
        with Image.open(io.BytesIO(data)) as source:
            if (
                source.width <= 0
                or source.height <= 0
                or source.width * source.height > config.MAX_IMAGE_PIXELS
            ):
                raise ImageProblem("This image is too large to process.")
            source.seek(0)
            image = ImageOps.exif_transpose(source)
            image.load()
    except ImageProblem:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageProblem("This image has too many pixels to process.") from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageProblem(
            "This file is not a supported JPEG, PNG, WEBP, HEIC or HEIF image."
        ) from exc
    except Exception as exc:  # pillow-heif can throw libheif-specific errors
        raise ImageProblem(f"Could not read this image: {exc}") from exc

    return _flatten_alpha(image)


def resize_long_edge(image: Image.Image, max_edge: int) -> Image.Image:
    width, height = image.size
    longest = max(width, height)
    if longest <= max_edge:
        return image
    scale = max_edge / float(longest)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


def prepare_preview(data: bytes) -> Image.Image:
    return resize_long_edge(decode_image(data), config.PREVIEW_LONG_EDGE)


def prepare_thumbnail(preview: Image.Image) -> Image.Image:
    return resize_long_edge(preview.copy(), config.THUMB_LONG_EDGE)


def to_bgr(image: Image.Image) -> np.ndarray:
    import cv2

    rgb = np.asarray(image, dtype=np.uint8)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def jpeg_bytes(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(
        buffer,
        format="JPEG",
        quality=quality,
        optimize=True,
        progressive=True,
    )
    return buffer.getvalue()


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def save_preview_and_thumb(
    photo_id: int, preview: Image.Image
) -> tuple[Path, Path]:
    preview_path = config.PREVIEWS_DIR / f"{photo_id}.jpg"
    thumb_path = config.THUMBS_DIR / f"{photo_id}.jpg"
    write_atomic(
        preview_path,
        jpeg_bytes(preview, config.JPEG_PREVIEW_QUALITY),
    )
    write_atomic(
        thumb_path,
        jpeg_bytes(prepare_thumbnail(preview), config.JPEG_THUMB_QUALITY),
    )
    return preview_path, thumb_path
