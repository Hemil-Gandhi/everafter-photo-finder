"""YuNet face detection and SFace recognition.

The two ONNX models are pretrained and downloaded on first use, so no training
happens at runtime. Embeddings are 128-d, L2-normalised float32 vectors.
"""

from __future__ import annotations

import logging
import threading
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

import config

log = logging.getLogger("everafter.faces")


class FaceEngineError(RuntimeError):
    pass


class NoFaceDetected(FaceEngineError):
    pass


def _download(url: str, destination: Path, minimum_bytes: int) -> None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Everafter-Photo-Finder/1.0"},
    )
    attempts = 3
    for attempt in range(1, attempts + 1):
        temporary = destination.with_name(destination.name + ".part")
        try:
            log.info("Downloading face model %s", destination.name)
            with urllib.request.urlopen(request, timeout=90) as response:
                with temporary.open("wb") as target:
                    total = 0
                    while True:
                        chunk = response.read(1024 * 256)
                        if not chunk:
                            break
                        target.write(chunk)
                        total += len(chunk)
            size = temporary.stat().st_size
            if size < minimum_bytes:
                raise FaceEngineError(
                    f"Downloaded model {destination.name} is unexpectedly small "
                    f"({size} bytes)."
                )
            temporary.replace(destination)
            return
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            if attempt == attempts:
                raise FaceEngineError(
                    f"Could not download the face model {destination.name}: {exc}"
                ) from exc
            time.sleep(1.5 * attempt)


class FaceEngine:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._detector: cv2.FaceDetectorYN | None = None
        self._recognizer: cv2.FaceRecognizerSF | None = None
        self._loading = False
        self._preload_started = False
        self._error: str | None = None

    # ------------------------------------------------------------------ models
    @property
    def ready(self) -> bool:
        return self._detector is not None and self._recognizer is not None

    def status(self) -> dict:
        return {
            "ready": self.ready,
            "loading": self._loading,
            "error": self._error,
        }

    def preload(self) -> None:
        with self._lock:
            if self._preload_started:
                return
            self._preload_started = True
        thread = threading.Thread(
            target=self._preload_safely, name="face-model-loader", daemon=True
        )
        thread.start()

    def _preload_safely(self) -> None:
        try:
            self.ensure_ready()
        except Exception:
            log.exception("Face model preload failed")

    def ensure_ready(self) -> None:
        with self._lock:
            if self.ready:
                return
            self._loading = True
            self._error = None
            try:
                yunet_path = self._ensure_model("yunet")
                sface_path = self._ensure_model("sface")
                detector = cv2.FaceDetectorYN.create(
                    str(yunet_path),
                    "",
                    (320, 320),
                    score_threshold=0.6,
                    nms_threshold=0.3,
                    top_k=5000,
                )
                recognizer = cv2.FaceRecognizerSF.create(str(sface_path), "")
                if detector is None or recognizer is None:
                    raise FaceEngineError("OpenCV could not initialise the models.")
                self._detector = detector
                self._recognizer = recognizer
                log.info("Face models ready")
            except Exception as exc:
                self._error = str(exc)
                self._detector = None
                self._recognizer = None
                if isinstance(exc, FaceEngineError):
                    raise
                raise FaceEngineError(f"Could not load face models: {exc}") from exc
            finally:
                self._loading = False

    def _ensure_model(self, kind: str) -> Path:
        filename, primary_url, fallback_url, minimum = config.MODEL_FILES[kind]
        destination = config.MODELS_DIR / filename
        if destination.exists() and destination.stat().st_size >= minimum:
            return destination
        config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            _download(primary_url, destination, minimum)
        except FaceEngineError as first_error:
            log.warning("Primary model download failed: %s", first_error)
            _download(fallback_url, destination, minimum)
        return destination

    # --------------------------------------------------------------- inference
    def detect(self, image_bgr: np.ndarray, score_threshold: float = 0.6) -> np.ndarray:
        self.ensure_ready()
        if image_bgr is None or image_bgr.size == 0:
            return np.empty((0, 15), dtype=np.float32)
        height, width = image_bgr.shape[:2]
        with self._lock:
            assert self._detector is not None
            self._detector.setScoreThreshold(score_threshold)
            self._detector.setInputSize((int(width), int(height)))
            _, faces = self._detector.detect(image_bgr)
        if faces is None:
            return np.empty((0, 15), dtype=np.float32)
        return np.asarray(faces, dtype=np.float32).reshape(-1, 15)

    def embedding(self, image_bgr: np.ndarray, face: np.ndarray) -> np.ndarray:
        self.ensure_ready()
        with self._lock:
            assert self._recognizer is not None
            aligned = self._recognizer.alignCrop(image_bgr, face)
            if aligned is None or aligned.size == 0:
                raise FaceEngineError("Could not align the detected face.")
            feature = self._recognizer.feature(aligned)
        vector = np.asarray(feature, dtype=np.float32).reshape(-1)
        if vector.size != 128:
            raise FaceEngineError(
                f"Unexpected embedding size ({vector.size}); expected 128."
            )
        norm = float(np.linalg.norm(vector))
        if norm < 1e-8:
            raise FaceEngineError("The face produced an empty embedding.")
        return vector / norm

    def embed_faces(self, image_bgr: np.ndarray) -> list[np.ndarray]:
        faces = self.detect(image_bgr)
        return [self.embedding(image_bgr, face) for face in faces]

    def selfie_embedding(self, image_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray, int]:
        """Use the largest face in a selfie, as specified by the product design."""
        faces = self.detect(image_bgr, score_threshold=0.5)
        if len(faces) == 0:
            raise NoFaceDetected(
                "We could not see a face. Move closer to a window and try a "
                "clear, front-facing photo."
            )
        areas = faces[:, 2] * faces[:, 3]
        largest = faces[int(np.argmax(areas))]
        if largest[2] < 56 or largest[3] < 56:
            raise NoFaceDetected(
                "That face is too small. Move a little closer and take the selfie again."
            )
        return self.embedding(image_bgr, largest), largest, len(faces)


_engine: FaceEngine | None = None
_engine_lock = threading.Lock()


def get_engine() -> FaceEngine:
    global _engine
    with _engine_lock:
        if _engine is None:
            _engine = FaceEngine()
        return _engine
