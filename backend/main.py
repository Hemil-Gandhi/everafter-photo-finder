"""Everafter — Family Photo Finder.

FastAPI serves the JSON API, protected media, and (on a laptop) the built
Angular UI. The hosted setup puts the Angular UI on Vercel and proxies /api
back to this service.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
import secrets
import threading
import time
import zlib
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import numpy as np
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field
from zipstream import ZipStream

import config
import db
import drive
import faces
import images
import scan

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("everafter")

PIN_RE = re.compile(r"^\d{4,12}$")
PIN_HASH_ITERATIONS = 600_000
_login_lock = threading.Lock()
_session_secret_cache: str | None = None


# --------------------------------------------------------------------------- app
@asynccontextmanager
async def lifespan(_: FastAPI):
    config.ensure_dirs()
    db.init_db()
    scan.reset_interrupted()
    global _session_secret_cache
    _session_secret_cache = db.session_secret()
    faces.get_engine().preload()
    log.info(
        "%s %s starting · data=%s · frontend=%s",
        config.APP_NAME,
        config.APP_VERSION,
        config.DATA_DIR,
        config.FRONTEND_DIST,
    )
    yield
    scan.cancel()


app = FastAPI(
    title="Everafter — Family Photo Finder",
    version=config.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if config.ENABLE_DOCS else None,
    redoc_url=None,
    openapi_url="/openapi.json" if config.ENABLE_DOCS else None,
)

if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and request.url.path in (
        "/api/search",
        "/api/setup/service-account",
    ):
        try:
            too_big = int(content_length) > (
                config.MAX_SELFIE_BYTES + 1024 * 1024
                if request.url.path == "/api/search"
                else config.MAX_SERVICE_ACCOUNT_BYTES + 1024 * 1024
            )
        except ValueError:
            too_big = False
        if too_big:
            return JSONResponse(
                status_code=413,
                content={
                    "detail": {
                        "code": "file_too_large",
                        "message": "That file is too large.",
                    }
                },
            )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(self), microphone=(), geolocation=()"
    )
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def api_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


# ------------------------------------------------------------------------- auth
def _hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, PIN_HASH_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        PIN_HASH_ITERATIONS,
        base64.b64encode(salt).decode(),
        base64.b64encode(digest).decode(),
    )


def _check_pin(pin: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", pin.encode("utf-8"), salt, int(iterations)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _session_secret() -> str:
    global _session_secret_cache
    if _session_secret_cache is None:
        _session_secret_cache = db.session_secret()
    return _session_secret_cache


def _new_session_token() -> str:
    issued = int(time.time())
    payload = f"v1.{issued}.{secrets.token_urlsafe(9)}"
    signature = hmac.new(
        _session_secret().encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    return f"{payload}.{signature}"


def _token_valid(token: str | None) -> bool:
    if not token:
        return False
    parts = token.split(".")
    if len(parts) != 4 or parts[0] != "v1":
        return False
    try:
        issued = int(parts[1])
    except ValueError:
        return False
    if issued > time.time() + 300 or time.time() - issued > config.SESSION_DAYS * 86400:
        return False
    payload = ".".join(parts[:3])
    expected = hmac.new(
        _session_secret().encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(parts[3], expected)


def _request_is_https(request: Request) -> bool:
    if request.url.scheme == "https":
        return True
    forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    return forwarded == "https"


def _cookie_is_secure(request: Request) -> bool:
    if config.COOKIE_SECURE_MODE == "true":
        return True
    if config.COOKIE_SECURE_MODE == "false":
        return False
    return _request_is_https(request)


def _set_session(response: Response, request: Request) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE,
        value=_new_session_token(),
        max_age=config.SESSION_DAYS * 86400,
        httponly=True,
        secure=_cookie_is_secure(request),
        samesite="lax",
        path="/",
    )


def require_session(request: Request) -> None:
    if not _token_valid(request.cookies.get(config.SESSION_COOKIE)):
        raise api_error(401, "unauthorized", "Please unlock the album again.")


def _setup_complete() -> bool:
    return bool(
        drive.service_account_status()["configured"] and db.get_setting("folder_id")
    )


class LoginIn(BaseModel):
    pin: str = Field(min_length=4, max_length=12)


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict:
    return {"ok": True}


@app.get("/api/status", include_in_schema=False)
def public_status() -> dict:
    return {
        "pin_set": bool(db.get_setting("pin_hash")),
        "app": config.APP_NAME,
        "version": config.APP_VERSION,
    }


@app.post("/api/login")
def login(payload: LoginIn, request: Request, response: Response) -> dict:
    pin = payload.pin.strip()
    if not PIN_RE.fullmatch(pin):
        raise api_error(400, "bad_pin", "Use 4 to 12 digits for your family PIN.")

    with _login_lock:
        now = time.time()
        locked_until = float(db.get_setting("pin_lock_until", "0") or "0")
        if locked_until > now:
            seconds = int(locked_until - now)
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "locked",
                    "message": (
                        "Too many wrong PINs. Try again in "
                        f"{max(1, seconds // 60 + 1)} minute(s)."
                    ),
                    "retry_after": seconds,
                },
                headers={"Retry-After": str(seconds)},
            )

        fails = int(db.get_setting("pin_fails", "0") or "0")
        if locked_until and locked_until <= now and fails >= config.PIN_ATTEMPTS:
            db.set_settings({"pin_fails": "0", "pin_lock_until": "0"})
            fails = 0

        stored = db.get_setting("pin_hash")
        if not stored:
            db.set_settings(
                {
                    "pin_hash": _hash_pin(pin),
                    "pin_fails": "0",
                    "pin_lock_until": "0",
                }
            )
            log.info("Family PIN created")
            _set_session(response, request)
            return {
                "ok": True,
                "created": True,
                "pin_set": True,
                "needs_setup": not _setup_complete(),
            }

        if not _check_pin(pin, stored):
            fails += 1
            if fails >= config.PIN_ATTEMPTS:
                locked_until = now + config.PIN_LOCK_SECONDS
                db.set_settings(
                    {
                        "pin_fails": str(fails),
                        "pin_lock_until": str(int(locked_until)),
                    }
                )
                time.sleep(0.25)
                raise HTTPException(
                    status_code=429,
                    detail={
                        "code": "locked",
                        "message": (
                            "Too many wrong PINs. This album is locked for "
                            "15 minutes."
                        ),
                        "retry_after": config.PIN_LOCK_SECONDS,
                    },
                    headers={"Retry-After": str(config.PIN_LOCK_SECONDS)},
                )
            db.set_setting("pin_fails", str(fails))
            time.sleep(0.2)
            raise HTTPException(
                status_code=401,
                detail={
                    "code": "wrong_pin",
                    "message": "That PIN is not right.",
                    "attempts_left": config.PIN_ATTEMPTS - fails,
                },
            )

        db.set_settings({"pin_fails": "0", "pin_lock_until": "0"})
        _set_session(response, request)
        return {
            "ok": True,
            "created": False,
            "pin_set": True,
            "needs_setup": not _setup_complete(),
        }


@app.post("/api/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(config.SESSION_COOKIE, path="/")
    return {"ok": True}


protected = APIRouter(prefix="/api", dependencies=[Depends(require_session)])


# ------------------------------------------------------------------------ state
@protected.get("/app-state")
def app_state() -> dict:
    account = drive.service_account_status()
    folder_id = db.get_setting("folder_id")
    folder_name = db.get_setting("folder_name")
    stats = db.photo_stats()
    last_scan = {
        "at": db.get_setting("last_scan_at"),
        "done": int(db.get_setting("last_scan_done", "0") or "0"),
        "failed": int(db.get_setting("last_scan_failed", "0") or "0"),
    }
    return {
        "app": config.APP_NAME,
        "version": config.APP_VERSION,
        "setup": {
            "complete": bool(account["configured"] and folder_id),
            "service_account": account,
            "folder": (
                {
                    "id": folder_id,
                    "name": folder_name or folder_id,
                    "url": f"https://drive.google.com/drive/folders/{folder_id}",
                }
                if folder_id
                else None
            ),
        },
        "photos": stats,
        "scan": scan.snapshot(),
        "last_scan": last_scan,
        "models": faces.get_engine().status(),
        "thresholds": {
            "match": config.MATCH_THRESHOLD,
            "maybe": config.MAYBE_THRESHOLD,
        },
        "backend_direct_downloads": bool(config.PUBLIC_BACKEND_URL),
    }


class FolderIn(BaseModel):
    url: str = Field(min_length=4, max_length=3000)


@protected.post("/setup/folder")
def setup_folder(payload: FolderIn) -> dict:
    if scan.is_running():
        raise api_error(409, "scan_running", "Stop the current scan before changing folders.")
    if not drive.service_account_status()["configured"]:
        raise api_error(
            400,
            "service_account_missing",
            "Add the Google service account JSON before choosing a folder.",
        )
    try:
        folder_id = drive.parse_folder_id(payload.url)
        folder = drive.verify_folder(folder_id)
    except drive.DriveError as exc:
        raise api_error(400, "folder_error", str(exc)) from exc

    previous_id = db.get_setting("folder_id")
    if previous_id and previous_id != folder_id:
        db.clear_photo_data()
        db.clear_cache_files()
        log.info("Folder changed: cleared old photo index")

    db.set_settings(
        {
            "folder_id": folder_id,
            "folder_name": folder.get("name") or folder_id,
        }
    )
    return {
        "ok": True,
        "folder": {
            "id": folder_id,
            "name": folder.get("name") or folder_id,
            "url": f"https://drive.google.com/drive/folders/{folder_id}",
        },
    }


@protected.post("/setup/service-account")
def setup_service_account(file: UploadFile = File(...)) -> dict:
    if scan.is_running():
        raise api_error(409, "scan_running", "Stop the current scan first.")
    raw = file.file.read(config.MAX_SERVICE_ACCOUNT_BYTES + 1)
    if len(raw) > config.MAX_SERVICE_ACCOUNT_BYTES:
        raise api_error(413, "file_too_large", "That service account file is too large.")
    try:
        email = drive.save_service_account(raw)
    except drive.DriveEnvManaged as exc:
        raise api_error(409, "env_managed", str(exc)) from exc
    except drive.DriveError as exc:
        raise api_error(400, "bad_service_account", str(exc)) from exc
    return {"ok": True, "service_account": drive.service_account_status(), "email": email}


@protected.delete("/setup/service-account")
def delete_service_account() -> dict:
    if config.SERVICE_ACCOUNT_JSON:
        raise api_error(
            409,
            "env_managed",
            "Remove GOOGLE_SERVICE_ACCOUNT_JSON in the hosting dashboard instead.",
        )
    try:
        config.SERVICE_ACCOUNT_FILE.unlink(missing_ok=True)
    except OSError as exc:
        raise api_error(500, "file_error", f"Could not delete the key: {exc}") from exc
    drive._reset_cache()  # credentials are process-wide
    return {"ok": True, "service_account": drive.service_account_status()}


# ------------------------------------------------------------------------ scan
@protected.post("/scan")
def start_scan(retry_failed: bool = False) -> dict:
    try:
        state = scan.start(retry_failed=retry_failed)
    except drive.DriveError as exc:
        raise api_error(400, "scan_start", str(exc)) from exc
    return {"ok": True, "scan": state}


@protected.get("/scan/status")
def scan_status() -> dict:
    return {"scan": scan.snapshot(), "photos": db.photo_stats()}


@protected.post("/scan/cancel")
def scan_cancel() -> dict:
    return {"ok": True, "scan": scan.cancel()}


@protected.post("/delete-face-data")
def delete_face_data() -> dict:
    if scan.is_running():
        raise api_error(409, "scan_running", "Stop the current scan before deleting data.")
    db.clear_photo_data()
    db.clear_cache_files()
    db.set_settings(
        {
            "last_scan_at": "",
            "last_scan_done": "0",
            "last_scan_failed": "0",
        }
    )
    return {"ok": True, "photos": db.photo_stats()}


# ---------------------------------------------------------------------- search
@protected.post("/search")
def search(selfie: UploadFile = File(...)) -> dict:
    raw = selfie.file.read(config.MAX_SELFIE_BYTES + 1)
    if len(raw) > config.MAX_SELFIE_BYTES:
        raise api_error(413, "selfie_too_large", "Please use a selfie under 15 MB.")
    if not raw:
        raise api_error(400, "empty_selfie", "That selfie looks empty. Try again.")
    try:
        prepared = images.prepare_preview(raw)
    except images.ImageProblem as exc:
        raise api_error(400, "invalid_image", str(exc)) from exc
    finally:
        # The selfie exists only in memory and is never written to disk.
        del raw

    engine = faces.get_engine()
    try:
        bgr = images.to_bgr(prepared)
        embedding, face_box, face_count = engine.selfie_embedding(bgr)
    except faces.NoFaceDetected as exc:
        raise api_error(422, "no_face", str(exc)) from exc
    except faces.FaceEngineError as exc:
        raise api_error(503, "models_unavailable", str(exc)) from exc

    rows = db.face_rows_for_search()
    stats = db.photo_stats()
    scan_state = scan.snapshot()

    matches: list[dict] = []
    maybe: list[dict] = []
    if rows:
        matrix = np.frombuffer(
            b"".join(row["embedding"] for row in rows), dtype="<f4"
        ).reshape(-1, 128)
        scores = matrix @ embedding
        best: dict[int, float] = {}
        meta: dict[int, dict] = {}
        for row, score in zip(rows, scores):
            photo_id = int(row["photo_id"])
            value = float(score)
            if photo_id not in best or value > best[photo_id]:
                best[photo_id] = value
                meta[photo_id] = {
                    "id": photo_id,
                    "name": row["name"],
                    "folder": row["folder"],
                    "width": row["width"],
                    "height": row["height"],
                    "thumb": f"/api/photos/{photo_id}/thumb",
                    "preview": f"/api/photos/{photo_id}/preview",
                }

        for photo_id, value in best.items():
            if value < config.MAYBE_THRESHOLD:
                continue
            item = {**meta[photo_id], "score": round(value, 4)}
            if value >= config.MATCH_THRESHOLD:
                matches.append(item)
            else:
                maybe.append(item)
        matches.sort(key=lambda item: item["score"], reverse=True)
        maybe.sort(key=lambda item: item["score"], reverse=True)

    box = [round(float(v), 1) for v in face_box[:4]]
    return {
        "matches": matches,
        "maybe": maybe,
        "counts": {"matches": len(matches), "maybe": len(maybe)},
        "face": {"box": box, "faces_detected": face_count},
        "indexed_photos": stats["ready"],
        "faces_indexed": stats["faces"],
        "scan": scan_state,
        "thresholds": {
            "match": config.MATCH_THRESHOLD,
            "maybe": config.MAYBE_THRESHOLD,
        },
        "incomplete": bool(scan_state["running"] or stats["pending"]),
    }


# ------------------------------------------------------------------------ media
def _ready_photo(photo_id: int):
    photo = db.get_photo(photo_id)
    if photo is None:
        raise api_error(404, "photo_missing", "That photo is no longer in the album.")
    if photo["status"] != "ready":
        raise api_error(404, "photo_not_ready", "That photo has not been scanned yet.")
    return photo


@protected.get("/photos/{photo_id}/thumb")
def photo_thumb(photo_id: int) -> FileResponse:
    photo = _ready_photo(photo_id)
    path = config.THUMBS_DIR / f"{photo['id']}.jpg"
    if not path.exists():
        raise api_error(404, "cache_missing", "The thumbnail is missing. Scan again.")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=86400"},
    )


@protected.get("/photos/{photo_id}/preview")
def photo_preview(photo_id: int) -> FileResponse:
    photo = _ready_photo(photo_id)
    path = config.PREVIEWS_DIR / f"{photo['id']}.jpg"
    if not path.exists():
        raise api_error(404, "cache_missing", "The preview is missing. Scan again.")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=86400"},
    )


def _content_type_for(photo) -> str:
    mime = (photo["mime_type"] or "").lower()
    if mime.startswith("image/"):
        return mime
    guessed, _ = mimetypes.guess_type(photo["name"])
    return guessed or "application/octet-stream"


def _attachment_header(filename: str) -> str:
    safe = re.sub(r'[\r\n"]', "", filename)
    ascii_name = safe.encode("ascii", "ignore").decode() or "photo"
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe)}"


def _inline_header(filename: str) -> str:
    safe = re.sub(r'[\r\n"]', "", filename)
    ascii_name = safe.encode("ascii", "ignore").decode() or "photo"
    return f"inline; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe)}"


@protected.get("/photos/{photo_id}/original")
def photo_original(photo_id: int) -> Response:
    photo = _ready_photo(photo_id)
    try:
        data = drive.download_bytes(photo["drive_id"])
    except drive.DriveError as exc:
        raise api_error(502, "drive_error", str(exc)) from exc
    return Response(
        content=data,
        media_type=_content_type_for(photo),
        headers={
            "Content-Disposition": _inline_header(photo["name"]),
            "Cache-Control": "private, no-store",
        },
    )


def _download_token(kind: str, photo_ids: list[int], ttl: int = config.DOWNLOAD_TOKEN_TTL) -> str:
    payload = json.dumps(
        {"k": kind, "ids": photo_ids, "exp": int(time.time()) + ttl},
        separators=(",", ":"),
    ).encode("utf-8")
    packed = zlib.compress(payload, 9)
    body = base64.urlsafe_b64encode(packed).rstrip(b"=")
    signature = base64.urlsafe_b64encode(
        hmac.new(_session_secret().encode(), body, hashlib.sha256).digest()
    ).rstrip(b"=")
    return f"{body.decode()}.{signature.decode()}"


def _read_download_token(token: str) -> tuple[str, list[int]]:
    try:
        body_b64, signature_b64 = token.split(".", 1)
        body = body_b64.encode()
        expected = base64.urlsafe_b64encode(
            hmac.new(_session_secret().encode(), body, hashlib.sha256).digest()
        ).rstrip(b"=")
        if not hmac.compare_digest(expected.decode(), signature_b64):
            raise ValueError("signature")
        padding = b"=" * (-len(body) % 4)
        payload = json.loads(zlib.decompress(base64.urlsafe_b64decode(body + padding)))
        if int(payload["exp"]) < time.time():
            raise ValueError("expired")
        kind = str(payload["k"])
        ids = [int(v) for v in payload["ids"]]
        if kind not in ("photo", "zip") or not ids:
            raise ValueError("payload")
        return kind, ids
    except Exception as exc:
        raise api_error(
            403, "download_expired", "This download link has expired. Please try again."
        ) from exc


def _download_url(token: str) -> str:
    path = f"/api/download/{token}"
    return f"{config.PUBLIC_BACKEND_URL}{path}" if config.PUBLIC_BACKEND_URL else path


@protected.get("/photos/{photo_id}/download")
def photo_download_redirect(photo_id: int) -> RedirectResponse:
    _ready_photo(photo_id)
    token = _download_token("photo", [photo_id])
    return RedirectResponse(_download_url(token), status_code=302)


class ZipIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=config.MAX_ZIP_PHOTOS)


@protected.post("/zip")
def make_zip(payload: ZipIn) -> dict:
    ids = list(dict.fromkeys(payload.ids))
    if len(ids) > config.MAX_ZIP_PHOTOS:
        raise api_error(400, "too_many", "Please select fewer photos.")
    existing = db.get_photos(ids)
    ready_ids = [row["id"] for row in existing if row["status"] == "ready"]
    if not ready_ids:
        raise api_error(404, "no_photos", "Those photos are no longer available.")
    token = _download_token("zip", ready_ids)
    if len(_download_url(token)) > 7500:
        raise api_error(400, "too_many", "Please select fewer photos for one download.")
    return {
        "ok": True,
        "url": _download_url(token),
        "count": len(ready_ids),
        "expires_in": config.DOWNLOAD_TOKEN_TTL,
    }


def _safe_filename(name: str) -> str:
    name = Path(name or "photo").name
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', "_", name).strip(" .")
    return name or "photo.jpg"


def _unique_arcname(used: set[str], folder: str, name: str) -> str:
    clean_folder = "/".join(
        part for part in (folder or "").split("/") if part not in ("", ".", "..")
    )
    base = _safe_filename(name)
    candidate = f"{clean_folder}/{base}" if clean_folder else base
    stem, suffix = os.path.splitext(candidate)
    counter = 2
    while candidate.lower() in used:
        candidate = f"{stem} ({counter}){suffix}"
        counter += 1
    used.add(candidate.lower())
    return candidate


def _zip_generator(photos: list) -> object:
    stream = ZipStream()
    used: set[str] = set()
    failures: list[str] = []

    def original_entry(drive_id: str, drive_name: str):
        try:
            yield drive.download_bytes(drive_id)
        except Exception as exc:
            log.warning("ZIP download failed for %s: %s", drive_name, exc)
            failures.append(drive_name)

    manifest_lines: list[str] = []

    for photo in photos:
        arcname = _unique_arcname(used, photo["folder"], photo["name"])
        manifest_lines.append(arcname)
        stream.add(original_entry(photo["drive_id"], photo["name"]), arcname)

    def manifest_entry():
        lines = [
            "Everafter photo download",
            f"Created: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            f"Photos requested: {len(photos)}",
            "",
            "Photos:",
            *[f"  {line}" for line in manifest_lines],
        ]
        if failures:
            lines += ["", "These files could not be downloaded from Google Drive:"]
            lines += [f"  {name}" for name in failures]
        yield "\n".join(lines).encode("utf-8")

    stream.add(manifest_entry(), "_Everafter download notes.txt")
    yield from stream


@app.get("/api/download/{token}", include_in_schema=False)
def download_with_token(token: str) -> Response:
    kind, ids = _read_download_token(token)
    if kind == "photo":
        if len(ids) != 1:
            raise api_error(400, "bad_download", "That download link is invalid.")
        photo = db.get_photo(ids[0])
        if photo is None or photo["status"] != "ready":
            raise api_error(404, "photo_missing", "That photo is no longer available.")
        try:
            data = drive.download_bytes(photo["drive_id"])
        except drive.DriveError as exc:
            raise api_error(502, "drive_error", str(exc)) from exc
        return Response(
            content=data,
            media_type=_content_type_for(photo),
            headers={
                "Content-Disposition": _attachment_header(photo["name"]),
                "Cache-Control": "private, no-store",
            },
        )

    photos = [row for row in db.get_photos(ids) if row["status"] == "ready"]
    if not photos:
        raise api_error(404, "photo_missing", "Those photos are no longer available.")
    filename = f"everafter-photos-{datetime.now().strftime('%Y%m%d-%H%M')}.zip"
    return StreamingResponse(
        _zip_generator(photos),
        media_type="application/zip",
        headers={
            "Content-Disposition": _attachment_header(filename),
            "Cache-Control": "private, no-store",
            "X-Accel-Buffering": "no",
        },
    )


# ----------------------------------------------------------------------- static
app.include_router(protected)


@app.get("/{full_path:path}", include_in_schema=False)
def angular_app(full_path: str):
    if full_path.startswith(("api/", "docs", "openapi.json")):
        raise api_error(404, "not_found", "Not found.")
    dist = config.FRONTEND_DIST
    index = dist / "index.html"
    if not index.exists():
        return JSONResponse(
            status_code=503,
            content={
                "detail": {
                    "code": "ui_not_built",
                    "message": (
                        "The Angular UI is not built yet. Run `npm run build` in "
                        "frontend/ or use the run script."
                    ),
                }
            },
        )
    requested = (dist / full_path).resolve()
    try:
        requested.relative_to(dist.resolve())
    except ValueError:
        raise api_error(404, "not_found", "Not found.")
    if full_path and requested.is_file():
        headers = {}
        if requested.name not in ("index.html",):
            headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return FileResponse(requested, headers=headers)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8000")),
        proxy_headers=True,
        forwarded_allow_ips="*",
    )
