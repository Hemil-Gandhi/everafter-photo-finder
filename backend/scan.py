"""Background Google Drive scan with per-photo commits and resumability."""

from __future__ import annotations

import copy
import logging
import threading
from datetime import datetime, timezone
from typing import Any

import config
import db
import drive
import faces
import images

log = logging.getLogger("everafter.scan")

_lock = threading.Lock()
_stop = threading.Event()
_thread: threading.Thread | None = None
_state: dict[str, Any] = {
    "running": False,
    "phase": "idle",
    "total": 0,
    "done": 0,
    "failed": 0,
    "message": "",
    "error": "",
    "started_at": None,
    "finished_at": None,
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _update(**values: Any) -> None:
    with _lock:
        _state.update(values)


def snapshot() -> dict[str, Any]:
    with _lock:
        return copy.deepcopy(_state)


def is_running() -> bool:
    with _lock:
        return bool(_state["running"])


def reset_interrupted() -> None:
    db.reset_processing()
    with _lock:
        _state.update(
            {
                "running": False,
                "phase": "idle",
                "total": 0,
                "done": 0,
                "failed": 0,
                "message": "",
                "error": "",
                "started_at": None,
                "finished_at": None,
            }
        )


def start(retry_failed: bool = False) -> dict[str, Any]:
    global _thread
    with _lock:
        if _state["running"]:
            return copy.deepcopy(_state)
    if not drive.service_account_status()["configured"]:
        raise drive.DriveNotConfigured(
            "Add the Google service account key in Setup before scanning."
        )
    if not db.get_setting("folder_id"):
        raise drive.DriveError("Choose a Google Drive folder in Setup before scanning.")
    with _lock:
        if _state["running"]:
            return copy.deepcopy(_state)
        _stop.clear()
        _state.update(
            {
                "running": True,
                "phase": "listing",
                "total": 0,
                "done": 0,
                "failed": 0,
                "message": "Looking through the shared album…",
                "error": "",
                "started_at": _now(),
                "finished_at": None,
            }
        )
        _thread = threading.Thread(
            target=_run,
            args=(retry_failed,),
            name="drive-scan",
            daemon=True,
        )
        _thread.start()
        return copy.deepcopy(_state)


def cancel() -> dict[str, Any]:
    _stop.set()
    with _lock:
        if _state["running"]:
            _state["message"] = "Stopping after the current photo…"
        return copy.deepcopy(_state)


def _set_counts(done: int, failed: int, message: str | None = None) -> None:
    with _lock:
        _state["done"] = done
        _state["failed"] = failed
        if message:
            _state["message"] = message


def _sync_index(folder_id: str, retry_failed: bool) -> int:
    remote = drive.list_images(folder_id)
    remote_by_id = {item["drive_id"]: item for item in remote}

    removed_cache_ids: list[int] = []
    with db.get_conn() as conn:
        existing = conn.execute("SELECT * FROM photos").fetchall()
        existing_by_drive = {row["drive_id"]: row for row in existing}
        now = db.utcnow()

        for row in existing:
            if row["drive_id"] not in remote_by_id:
                removed_cache_ids.append(row["id"])
                conn.execute("DELETE FROM photos WHERE id = ?", (row["id"],))
                conn.execute("DELETE FROM faces WHERE photo_id = ?", (row["id"],))

        for remote_id, item in remote_by_id.items():
            row = existing_by_drive.get(remote_id)
            if row is None:
                conn.execute(
                    """
                    INSERT INTO photos(
                        drive_id, name, md5, mime_type, folder, status,
                        created_at, updated_at
                    ) VALUES(?, ?, ?, ?, ?, 'pending', ?, ?)
                    """,
                    (
                        item["drive_id"],
                        item["name"],
                        item["md5"],
                        item["mime_type"],
                        item["folder"],
                        now,
                        now,
                    ),
                )
                continue

            changed = row["md5"] != item["md5"]
            if changed:
                conn.execute(
                    "DELETE FROM faces WHERE photo_id = ?", (row["id"],)
                )
                conn.execute(
                    """
                    UPDATE photos
                    SET name = ?, md5 = ?, mime_type = ?, folder = ?,
                        status = 'pending', error = NULL, width = NULL,
                        height = NULL, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        item["name"],
                        item["md5"],
                        item["mime_type"],
                        item["folder"],
                        now,
                        row["id"],
                    ),
                )
                removed_cache_ids.append(row["id"])
            else:
                conn.execute(
                    "UPDATE photos SET name = ?, mime_type = ?, folder = ?, updated_at = ? "
                    "WHERE id = ?",
                    (item["name"], item["mime_type"], item["folder"], now, row["id"]),
                )
                if row["status"] == "failed" and retry_failed:
                    conn.execute(
                        "UPDATE photos SET status = 'pending', error = NULL, updated_at = ? "
                        "WHERE id = ?",
                        (now, row["id"]),
                    )
                elif row["status"] == "processing":
                    conn.execute(
                        "UPDATE photos SET status = 'pending', updated_at = ? WHERE id = ?",
                        (now, row["id"]),
                    )

        pending = conn.execute(
            "SELECT id FROM photos WHERE status = 'pending' ORDER BY id"
        ).fetchall()

    for photo_id in set(removed_cache_ids):
        db.remove_photo_cache(photo_id)

    log.info(
        "Drive index: %s images total, %s queued", len(remote), len(pending)
    )
    return len(pending)


def _mark_processing(photo_id: int) -> None:
    with db.get_conn() as conn:
        conn.execute("DELETE FROM faces WHERE photo_id = ?", (photo_id,))
        conn.execute(
            "UPDATE photos SET status = 'processing', error = NULL, updated_at = ? "
            "WHERE id = ?",
            (db.utcnow(), photo_id),
        )


def _store_result(photo_id: int, width: int, height: int, vectors: list[Any]) -> None:
    import numpy as np

    rows = [
        (photo_id, np.asarray(vector, dtype="<f4").tobytes()) for vector in vectors
    ]
    with db.get_conn() as conn:
        conn.execute("DELETE FROM faces WHERE photo_id = ?", (photo_id,))
        conn.executemany(
            "INSERT INTO faces(photo_id, embedding) VALUES(?, ?)", rows
        )
        conn.execute(
            "UPDATE photos SET status = 'ready', error = NULL, width = ?, height = ?, "
            "updated_at = ? WHERE id = ?",
            (width, height, db.utcnow(), photo_id),
        )


def _mark_failed(photo_id: int, message: str) -> None:
    with db.get_conn() as conn:
        conn.execute("DELETE FROM faces WHERE photo_id = ?", (photo_id,))
        conn.execute(
            "UPDATE photos SET status = 'failed', error = ?, updated_at = ? WHERE id = ?",
            (message[:600], db.utcnow(), photo_id),
        )
    db.remove_photo_cache(photo_id)


def _run(retry_failed: bool) -> None:
    done = 0
    failed = 0
    try:
        folder_id = db.get_setting("folder_id")
        if not folder_id:
            raise drive.DriveError("No folder is configured.")
        _set_counts(0, 0, "Looking through the shared album…")
        _sync_index(folder_id, retry_failed)

        engine = faces.get_engine()
        engine.ensure_ready()

        with db.get_conn() as conn:
            photos = conn.execute(
                "SELECT * FROM photos WHERE status = 'pending' ORDER BY id"
            ).fetchall()

        total = len(photos)
        _update(
            phase="scanning",
            total=total,
            done=0,
            failed=0,
            message=(
                f"Scanning {total} new photo{'s' if total != 1 else ''}…"
                if total
                else "Everything is up to date."
            ),
        )

        for index, photo in enumerate(photos, start=1):
            if _stop.is_set():
                _update(
                    running=False,
                    phase="cancelled",
                    done=done,
                    failed=failed,
                    message="Scan stopped. You can resume whenever you like.",
                    finished_at=_now(),
                )
                return

            _update(
                message=(
                    f"Scanning {index} of {total} · {photo['name']}"
                    if total
                    else ""
                )
            )
            _mark_processing(photo["id"])
            try:
                raw = drive.download_bytes(photo["drive_id"])
                preview = images.prepare_preview(raw)
                del raw
                images.save_preview_and_thumb(photo["id"], preview)
                bgr = images.to_bgr(preview)
                detected = engine.detect(bgr)
                vectors = [engine.embedding(bgr, face) for face in detected]
                del bgr
                _store_result(photo["id"], preview.width, preview.height, vectors)
                done += 1
                _set_counts(done, failed)
            except Exception as exc:
                failed += 1
                log.warning("Photo %s failed: %s", photo["name"], exc)
                _mark_failed(photo["id"], str(exc))
                _set_counts(done, failed)

        _update(
            running=False,
            phase="done",
            total=total,
            done=done,
            failed=failed,
            message=(
                "Scan complete."
                if failed == 0
                else f"Scan complete with {failed} problem{'s' if failed != 1 else ''}."
            ),
            finished_at=_now(),
        )
        db.set_settings(
            {
                "last_scan_at": _now(),
                "last_scan_done": str(done),
                "last_scan_failed": str(failed),
            }
        )
        log.info("Scan finished: %s ready, %s failed", done, failed)
    except Exception as exc:
        log.exception("Scan stopped with an error")
        db.set_setting("last_scan_at", _now())
        _update(
            running=False,
            phase="failed",
            done=done,
            failed=failed,
            message="The scan stopped.",
            error=str(exc),
            finished_at=_now(),
        )
