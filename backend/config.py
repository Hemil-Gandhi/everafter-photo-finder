"""Runtime configuration for Family Photo Finder.

Everything can be overridden with environment variables, which keeps the same
code usable for the one-laptop setup and for the hosted (Render) deployment.
"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "Everafter"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent


def _path(name: str, default: Path) -> Path:
    raw = os.environ.get(name, "").strip()
    return Path(raw).expanduser().resolve() if raw else default.resolve()


# On a laptop DATA_DIR is backend/. On Render it points at the mounted disk.
DATA_DIR = _path("DATA_DIR", BASE_DIR)
DB_PATH = _path("DB_PATH", DATA_DIR / "data.db")
CACHE_DIR = _path("CACHE_DIR", DATA_DIR / "cache")
THUMBS_DIR = CACHE_DIR / "thumbs"
PREVIEWS_DIR = CACHE_DIR / "previews"
MODELS_DIR = _path("MODELS_DIR", DATA_DIR / "models")
SERVICE_ACCOUNT_FILE = _path(
    "GOOGLE_SERVICE_ACCOUNT_FILE", DATA_DIR / "service-account.json"
)
FRONTEND_DIST = _path(
    "FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist" / "frontend" / "browser"
)

# Google Drive
GOOGLE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
SERVICE_ACCOUNT_JSON = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()

# Face matching. Keep both thresholds here.
MATCH_THRESHOLD = float(os.environ.get("MATCH_THRESHOLD", "0.38"))
MAYBE_THRESHOLD = float(os.environ.get("MAYBE_THRESHOLD", "0.32"))
if not (0.0 < MAYBE_THRESHOLD <= MATCH_THRESHOLD <= 1.0):
    raise RuntimeError("MAYBE_THRESHOLD must be > 0 and <= MATCH_THRESHOLD <= 1")

PREVIEW_LONG_EDGE = 1600
THUMB_LONG_EDGE = 400
JPEG_PREVIEW_QUALITY = 88
JPEG_THUMB_QUALITY = 82
MAX_IMAGE_PIXELS = 250_000_000
MAX_SELFIE_BYTES = int(os.environ.get("MAX_SELFIE_BYTES", str(15 * 1024 * 1024)))
MAX_SERVICE_ACCOUNT_BYTES = 32 * 1024
MAX_ORIGINAL_BYTES = int(os.environ.get("MAX_ORIGINAL_BYTES", str(120 * 1024 * 1024)))
MAX_ZIP_PHOTOS = 2000

# Security
PIN_ATTEMPTS = 5
PIN_LOCK_SECONDS = 15 * 60
SESSION_DAYS = int(os.environ.get("SESSION_DAYS", "30"))
SESSION_COOKIE = "everafter_session"
SESSION_SECRET_ENV = os.environ.get("SESSION_SECRET", "").strip()
COOKIE_SECURE_MODE = os.environ.get("COOKIE_SECURE", "auto").strip().lower()
DOWNLOAD_TOKEN_TTL = 15 * 60

# Public URL of this backend. Render provides RENDER_EXTERNAL_URL automatically.
# Used only for direct original/ZIP downloads; normal API calls go through the
# Vercel proxy and therefore work without CORS.
PUBLIC_BACKEND_URL = (
    os.environ.get("PUBLIC_BACKEND_URL", "").strip()
    or os.environ.get("RENDER_EXTERNAL_URL", "").strip()
).rstrip("/")

CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
ENABLE_DOCS = os.environ.get("ENABLE_DOCS", "0").strip() == "1"

MODEL_FILES = {
    "yunet": (
        "face_detection_yunet_2023mar.onnx",
        "https://github.com/opencv/opencv_zoo/raw/main/models/"
        "face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
        "models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        100_000,
    ),
    "sface": (
        "face_recognition_sface_2021dec.onnx",
        "https://github.com/opencv/opencv_zoo/raw/main/models/"
        "face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
        "models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        5_000_000,
    ),
}

IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
    "image/heic-sequence",
    "image/heif-sequence",
}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def ensure_dirs() -> None:
    for directory in (DATA_DIR, CACHE_DIR, THUMBS_DIR, PREVIEWS_DIR, MODELS_DIR):
        directory.mkdir(parents=True, exist_ok=True)
