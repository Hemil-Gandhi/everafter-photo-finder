"""Google Drive read-only access for a family-shared folder."""

from __future__ import annotations

import io
import json
import logging
import random
import re
import socket
import ssl
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

import config

log = logging.getLogger("everafter.drive")

FOLDER_MIME = "application/vnd.google-apps.folder"
FOLDER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,}$")
RETRY_STATUSES = {408, 429, 500, 502, 503, 504}
RETRY_REASONS = {"rateLimitExceeded", "userRateLimitExceeded", "backendError"}


class DriveError(RuntimeError):
    pass


class DriveNotConfigured(DriveError):
    pass


class DriveEnvManaged(DriveError):
    pass


class DriveNotShared(DriveError):
    pass


def _load_service_account_info() -> dict[str, Any]:
    source = "environment"
    if config.SERVICE_ACCOUNT_JSON:
        raw = config.SERVICE_ACCOUNT_JSON
    else:
        path = config.SERVICE_ACCOUNT_FILE
        if not path.exists():
            raise DriveNotConfigured(
                "No Google service account is configured yet. Add the JSON key "
                "in Setup."
            )
        source = str(path)
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise DriveNotConfigured(f"Could not read the service account file: {exc}") from exc

    try:
        info = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DriveNotConfigured(
            f"The service account JSON is not valid JSON ({source})."
        ) from exc

    if not isinstance(info, dict):
        raise DriveNotConfigured("The service account JSON must be an object.")
    missing = [
        key for key in ("client_email", "private_key", "token_uri") if not info.get(key)
    ]
    if missing:
        raise DriveNotConfigured(
            "The service account JSON is missing: " + ", ".join(missing) + "."
        )
    if info.get("type") not in (None, "service_account"):
        raise DriveNotConfigured("That JSON file is not a Google service account key.")
    if not str(info.get("private_key", "")).startswith("-----BEGIN PRIVATE KEY-----"):
        raise DriveNotConfigured("The service account private key looks invalid.")
    return info


def _info_cache_key(path: Path) -> tuple[str, float, int]:
    if config.SERVICE_ACCOUNT_JSON:
        return ("env", 0.0, len(config.SERVICE_ACCOUNT_JSON))
    try:
        stat = path.stat()
        return ("file", stat.st_mtime, stat.st_size)
    except OSError:
        return ("file", 0.0, 0)


_info_lock = threading.Lock()
_cached_info: dict[str, Any] | None = None
_cached_key: tuple[str, float, int] | None = None
_generation = 0
_tls = threading.local()


def _reset_cache() -> None:
    global _cached_info, _cached_key, _generation
    with _info_lock:
        _cached_info = None
        _cached_key = None
        _generation += 1


def save_service_account(raw: bytes) -> str:
    """Validate and atomically save a user-supplied service-account key."""
    if config.SERVICE_ACCOUNT_JSON:
        raise DriveEnvManaged(
            "This deployment manages the Google key with an environment variable. "
            "Update GOOGLE_SERVICE_ACCOUNT_JSON in the hosting dashboard instead."
        )
    if len(raw) > config.MAX_SERVICE_ACCOUNT_BYTES:
        raise DriveError("The service account file is too large.")
    try:
        info = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DriveError("That file is not a valid JSON key.") from exc
    if not isinstance(info, dict) or info.get("type") != "service_account":
        raise DriveError("That JSON is not a Google service account key.")
    for key in ("client_email", "private_key", "token_uri"):
        if not info.get(key):
            raise DriveError(f"The service account key is missing '{key}'.")
    if not str(info["private_key"]).startswith("-----BEGIN PRIVATE KEY-----"):
        raise DriveError("The service account private key looks invalid.")

    path = config.SERVICE_ACCOUNT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(info, indent=2), encoding="utf-8")
    try:
        temp.chmod(0o600)
    except OSError:
        pass
    temp.replace(path)
    _reset_cache()
    log.info("Service account key saved")
    return info["client_email"]


def service_account_status() -> dict[str, Any]:
    try:
        info = _load_service_account_info()
    except DriveError as exc:
        return {
            "configured": False,
            "email": None,
            "source": "environment" if config.SERVICE_ACCOUNT_JSON else None,
            "error": str(exc),
            "managed_by_env": bool(config.SERVICE_ACCOUNT_JSON),
        }
    return {
        "configured": True,
        "email": info.get("client_email"),
        "source": "environment" if config.SERVICE_ACCOUNT_JSON else str(config.SERVICE_ACCOUNT_FILE),
        "error": None,
        "managed_by_env": bool(config.SERVICE_ACCOUNT_JSON),
    }


def _credentials_service():
    info = _load_service_account_info()
    key = _info_cache_key(config.SERVICE_ACCOUNT_FILE)
    with _info_lock:
        global _cached_info, _cached_key
        if _cached_info is None or _cached_key != key:
            _cached_info = info
            _cached_key = key
        info = _cached_info
        generation = _generation

    thread_service = getattr(_tls, "service", None)
    if (
        thread_service is not None
        and getattr(_tls, "generation", None) == generation
        and getattr(_tls, "key", None) == key
    ):
        return thread_service

    try:
        credentials = service_account.Credentials.from_service_account_info(
            info, scopes=[config.GOOGLE_SCOPE]
        )
        service = build("drive", "v3", credentials=credentials, cache_discovery=False)
    except Exception as exc:
        raise DriveNotConfigured(f"Could not start Google Drive: {exc}") from exc

    _tls.service = service
    _tls.generation = generation
    _tls.key = key
    return service


def _http_error_details(error: HttpError) -> tuple[int, str]:
    status = int(getattr(error.resp, "status", 0) or 0)
    reason = ""
    try:
        payload = json.loads(error.content.decode("utf-8"))
        errors = payload.get("error", {}).get("errors", [])
        if errors:
            reason = str(errors[0].get("reason", ""))
    except Exception:
        pass
    return status, reason


def _should_retry(error: Exception) -> bool:
    if isinstance(error, HttpError):
        status, reason = _http_error_details(error)
        return status in RETRY_STATUSES or reason in RETRY_REASONS
    return isinstance(
        error,
        (
            TimeoutError,
            socket.timeout,
            ConnectionError,
            ConnectionResetError,
            ssl.SSLError,
        ),
    )


def _backoff(attempt: int, error: Exception | None = None) -> None:
    delay = min(20.0, 0.8 * (2 ** (attempt - 1))) + random.uniform(0, 0.5)
    if isinstance(error, HttpError):
        header = None
        try:
            header = error.resp.get("retry-after")
        except Exception:
            header = None
        if header:
            try:
                delay = min(30.0, max(delay, float(header)))
            except ValueError:
                pass
    time.sleep(delay)


def _execute(request, attempts: int = 5):
    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return request.execute()
        except Exception as exc:
            last = exc
            if attempt == attempts or not _should_retry(exc):
                raise
            log.warning("Drive request failed (attempt %s/%s): %s", attempt, attempts, exc)
            _backoff(attempt, exc)
    assert last is not None
    raise last


def parse_folder_id(value: str) -> str:
    value = (value or "").strip()
    if not value:
        raise DriveError("Paste the Google Drive folder link first.")
    if FOLDER_ID_RE.fullmatch(value):
        return value
    try:
        parsed = urlparse(value if "://" in value else f"https://{value}")
    except ValueError as exc:
        raise DriveError("That does not look like a Google Drive folder link.") from exc
    host = parsed.netloc.lower()
    if "drive.google.com" not in host and "googleusercontent.com" not in host:
        raise DriveError("Please paste a drive.google.com folder link.")
    match = re.search(r"/folders/([A-Za-z0-9_-]{10,})", parsed.path)
    if match:
        return match.group(1)
    query_id = parse_qs(parsed.query).get("id", [None])[0]
    if query_id and FOLDER_ID_RE.fullmatch(query_id):
        return query_id
    raise DriveError(
        "That link does not contain a folder ID. Open the folder in Google Drive "
        "and copy the whole URL."
    )


def _translate_error(error: Exception, folder: bool = False) -> DriveError:
    if isinstance(error, DriveError):
        return error
    if isinstance(error, HttpError):
        status, reason = _http_error_details(error)
        try:
            email = _load_service_account_info().get("client_email")
        except DriveError:
            email = None
        if status == 404:
            if folder:
                return DriveNotShared(
                    "Google Drive could not find that folder. Share it with "
                    f"{email or 'the service account'} as Viewer, then try again."
                )
            return DriveError("A photo no longer exists in Google Drive.")
        if status == 403:
            if reason in ("rateLimitExceeded", "userRateLimitExceeded"):
                return DriveError("Google Drive is rate-limiting us. Try again shortly.")
            return DriveNotShared(
                "Google Drive denied access. Share the folder with "
                f"{email or 'the service account'} as Viewer."
            )
        if status == 401:
            return DriveError("Google rejected the service account key. Add a new key.")
        return DriveError(f"Google Drive returned an error ({status} {reason}).")
    if isinstance(error, (TimeoutError, socket.timeout, ConnectionError, ssl.SSLError)):
        return DriveError("Could not reach Google Drive. Check your internet connection.")
    return DriveError(f"Google Drive error: {error}")


def verify_folder(folder_id: str) -> dict[str, Any]:
    try:
        service = _credentials_service()
        request = service.files().get(
            fileId=folder_id,
            fields="id,name,mimeType,driveId",
            supportsAllDrives=True,
        )
        data = _execute(request, attempts=4)
    except Exception as exc:
        raise _translate_error(exc, folder=True) from exc
    if data.get("mimeType") != FOLDER_MIME:
        raise DriveError("That link points to a file, not a folder.")
    return data


def list_images(folder_id: str) -> list[dict[str, Any]]:
    """Recursively list image files, preserving folder paths for ZIP names."""
    try:
        service = _credentials_service()
    except DriveError:
        raise

    images: list[dict[str, Any]] = []
    seen_folders: set[str] = set()
    stack: list[tuple[str, str]] = [(folder_id, "")]
    fields = (
        "nextPageToken, files(id,name,mimeType,md5Checksum,modifiedTime,size)"
    )

    while stack:
        current_id, current_path = stack.pop()
        if current_id in seen_folders:
            continue
        seen_folders.add(current_id)
        page_token: str | None = None
        while True:
            try:
                request = service.files().list(
                    q=f"'{current_id}' in parents and trashed = false",
                    fields=fields,
                    pageSize=1000,
                    pageToken=page_token,
                    includeItemsFromAllDrives=True,
                    supportsAllDrives=True,
                    corpora="allDrives",
                )
                page = _execute(request, attempts=5)
            except Exception as exc:
                raise _translate_error(exc) from exc

            for item in page.get("files", []):
                mime = item.get("mimeType", "")
                name = item.get("name", "")
                if mime == FOLDER_MIME:
                    stack.append((item["id"], f"{current_path}{name}/"))
                    continue
                extension = Path(name).suffix.lower()
                if mime in config.IMAGE_MIME_TYPES or extension in config.IMAGE_EXTENSIONS:
                    size = int(item.get("size") or 0)
                    fingerprint = item.get("md5Checksum") or (
                        f"mtime:{item.get('modifiedTime', '')}:{size}"
                    )
                    images.append(
                        {
                            "drive_id": item["id"],
                            "name": name or "photo",
                            "md5": fingerprint,
                            "mime_type": mime or None,
                            "folder": current_path.rstrip("/"),
                            "size": size,
                            "modified_time": item.get("modifiedTime"),
                        }
                    )
            page_token = page.get("nextPageToken")
            if not page_token:
                break

    images.sort(key=lambda item: (item["folder"].lower(), item["name"].lower()))
    return images


def download_bytes(file_id: str) -> bytes:
    service = _credentials_service()
    last: Exception | None = None
    for attempt in range(1, 5):
        buffer = io.BytesIO()
        try:
            request = service.files().get_media(
                fileId=file_id,
                supportsAllDrives=True,
                acknowledgeAbuse=False,
            )
            downloader = MediaIoBaseDownload(buffer, request, chunksize=8 * 1024 * 1024)
            done = False
            while not done:
                _, done = downloader.next_chunk(num_retries=0)
                if buffer.tell() > config.MAX_ORIGINAL_BYTES:
                    raise DriveError("This file is too large to process.")
            return buffer.getvalue()
        except Exception as exc:
            last = exc
            if isinstance(exc, DriveError):
                raise
            if attempt == 4 or not _should_retry(exc):
                raise _translate_error(exc) from exc
            log.warning("Download failed (attempt %s/4): %s", attempt, exc)
            _backoff(attempt, exc)
    assert last is not None
    raise _translate_error(last)
