"""Phase-1 local folder test for the face engine.

This does not use Google Drive, FastAPI, or the database. Point it at a local
folder of photos (and optionally a selfie) to confirm that YuNet + SFace find
the same person consistently before wiring up the rest of the app.

Examples:
    python local_test.py --folder "C:\\Photos\\Wedding"
    python local_test.py --folder "C:\\Photos\\Wedding" --probe me.jpg

Exit code 0 means at least one match was found when --probe is supplied.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

import config
import faces
import images

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def image_paths(folder: Path) -> list[Path]:
    return sorted(
        path
        for path in folder.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Index a local folder with YuNet + SFace (no Drive)."
    )
    parser.add_argument("--folder", required=True, type=Path)
    parser.add_argument(
        "--probe",
        type=Path,
        help="A selfie to search for. Prints the best matches across the folder.",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=config.MATCH_THRESHOLD,
        help=f"Cosine similarity for a match (default {config.MATCH_THRESHOLD}).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Only read the first N photos (0 = all).",
    )
    args = parser.parse_args()

    if not args.folder.is_dir():
        print(f"Not a folder: {args.folder}", file=sys.stderr)
        return 2

    paths = image_paths(args.folder)
    if args.limit > 0:
        paths = paths[: args.limit]
    if not paths:
        print(f"No JPG/PNG/WEBP/HEIC files in {args.folder}", file=sys.stderr)
        return 2

    print(f"Models: {config.MODELS_DIR}")
    engine = faces.get_engine()
    engine.ensure_ready()
    print(f"Face engine ready. Reading {len(paths)} photo(s)...\n")

    embeddings: list[tuple[Path, list[np.ndarray]]] = []
    failed = 0
    started = __import__("time").perf_counter()

    for index, path in enumerate(paths, start=1):
        try:
            preview = images.prepare_preview(path.read_bytes())
            bgr = images.to_bgr(preview)
            detections = engine.detect(bgr)
            vectors = [engine.embedding(bgr, face) for face in detections]
            embeddings.append((path, vectors))
            label = f"{len(vectors)} face" + ("" if len(vectors) == 1 else "s")
            print(f"[{index:>3}/{len(paths)}] {path.name}: {label}")
        except Exception as exc:
            failed += 1
            print(f"[{index:>3}/{len(paths)}] {path.name}: skipped ({exc})")

    elapsed = __import__("time").perf_counter() - started
    with_faces = sum(1 for _, vectors in embeddings if vectors)
    total_faces = sum(len(vectors) for _, vectors in embeddings)
    print(
        f"\nDone in {elapsed:.1f}s: {len(embeddings)} readable, "
        f"{with_faces} with faces, {total_faces} faces, {failed} skipped."
    )

    if not args.probe:
        return 0

    if not args.probe.is_file():
        print(f"Probe not found: {args.probe}", file=sys.stderr)
        return 2

    try:
        probe_image = images.prepare_preview(args.probe.read_bytes())
        probe_vector, box, faces_seen = engine.selfie_embedding(
            images.to_bgr(probe_image)
        )
    except Exception as exc:
        print(f"\nCould not read the probe: {exc}", file=sys.stderr)
        return 1

    print(
        f"\nProbe: {args.probe.name} — {faces_seen} face(s), "
        f"largest box {box[2]:.0f}×{box[3]:.0f}px"
    )

    scored: list[tuple[float, Path]] = []
    for path, vectors in embeddings:
        if vectors:
            best = max(float(np.dot(probe_vector, vector)) for vector in vectors)
            scored.append((best, path))
    scored.sort(reverse=True)

    if not scored:
        print("No faces were available to compare.", file=sys.stderr)
        return 1

    print("\nBest matches:")
    for score, path in scored[:15]:
        marker = "MATCH" if score >= args.threshold else "     "
        print(f"  {score:0.3f}  {marker}  {path.name}")

    matches = sum(1 for score, _ in scored if score >= args.threshold)
    print(
        f"\n{matches} photo(s) at or above {args.threshold:.2f}. "
        "This is the same number the app will put under “Your photos”."
    )
    return 0 if matches else 1


if __name__ == "__main__":
    raise SystemExit(main())
