"""Detect, embed, and anti-spoof one JPEG. Models load once per process."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from app.config import models_dir
from app.face.catalog import MODELS

_LOCK = threading.Lock()
_RUNTIME: dict[str, Any] | None = None

LIVE_CLASS = 1
CROP_SCALE = 2.7
LABELS = ("paper", "real", "screen")


@dataclass
class FrameResult:
    index: int
    width: int
    height: int
    face_count: int
    detect_ms: float | None
    embed_ms: float | None
    antispoof_ms: float | None
    embedding_dim: int | None
    live_probability: float | None
    antispoof_label: str | None
    error: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "width": self.width,
            "height": self.height,
            "face_count": self.face_count,
            "detect_ms": _round(self.detect_ms),
            "embed_ms": _round(self.embed_ms),
            "antispoof_ms": _round(self.antispoof_ms),
            "embedding_dim": self.embedding_dim,
            "live_probability": _round(self.live_probability, 4),
            "antispoof_label": self.antispoof_label,
            "error": self.error,
        }


def models_present() -> bool:
    folder = models_dir()
    return all((folder / model.filename).is_file() for model in MODELS)


def process_frames(blobs: list[bytes]) -> dict[str, Any]:
    """Run the three models on each JPEG. Safe for one shared OpenCV net."""
    with _LOCK:
        started = time.perf_counter()
        runtime = _load()
        frames = [_one_frame(index, blob, runtime) for index, blob in enumerate(blobs)]
        total_ms = (time.perf_counter() - started) * 1000
        return {
            "ok": all(frame.error is None for frame in frames),
            "frames": [frame.as_dict() for frame in frames],
            "total_ms": round(total_ms, 1),
            "models_load_ms": round(runtime["load_ms"], 1),
        }


def expanded_box(
    src_w: int,
    src_h: int,
    bbox: tuple[float, float, float, float],
    scale: float,
) -> tuple[int, int, int, int]:
    """Same crop expansion as Silent-Face-Anti-Spoofing (scale 2.7 for MiniFASNetV2)."""
    x, y, box_w, box_h = bbox
    if box_w <= 0 or box_h <= 0:
        return 0, 0, max(src_w - 1, 0), max(src_h - 1, 0)
    scale = min((src_h - 1) / box_h, min((src_w - 1) / box_w, scale))
    new_width = box_w * scale
    new_height = box_h * scale
    center_x = box_w / 2 + x
    center_y = box_h / 2 + y
    left = center_x - new_width / 2
    top = center_y - new_height / 2
    right = center_x + new_width / 2
    bottom = center_y + new_height / 2
    if left < 0:
        right -= left
        left = 0
    if top < 0:
        bottom -= top
        top = 0
    if right > src_w - 1:
        left -= right - src_w + 1
        right = src_w - 1
    if bottom > src_h - 1:
        top -= bottom - src_h + 1
        bottom = src_h - 1
    return int(left), int(top), int(right), int(bottom)


def _load() -> dict[str, Any]:
    global _RUNTIME
    if _RUNTIME is not None:
        return _RUNTIME
    folder = models_dir()
    paths = {model.name: folder / model.filename for model in MODELS}
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing model files: " + ", ".join(missing))
    started = time.perf_counter()
    detector = cv2.FaceDetectorYN.create(str(paths["yunet"]), "", (320, 320), 0.8, 0.3, 5000)
    recognizer = cv2.FaceRecognizerSF.create(str(paths["sface"]), "")
    antispoof = cv2.dnn.readNetFromONNX(str(paths["minifasnet_v2"]))
    _RUNTIME = {
        "detector": detector,
        "recognizer": recognizer,
        "antispoof": antispoof,
        "load_ms": (time.perf_counter() - started) * 1000,
    }
    return _RUNTIME


def reset_runtime_for_tests() -> None:
    global _RUNTIME
    with _LOCK:
        _RUNTIME = None


def _one_frame(index: int, blob: bytes, runtime: dict[str, Any]) -> FrameResult:
    array = np.frombuffer(blob, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if image is None:
        return FrameResult(index, 0, 0, 0, None, None, None, None, None, None, "not_an_image")
    height, width = image.shape[:2]
    detector = runtime["detector"]
    detector.setInputSize((width, height))
    started = time.perf_counter()
    _, faces = detector.detect(image)
    detect_ms = (time.perf_counter() - started) * 1000
    face_count = 0 if faces is None else int(faces.shape[0])
    if face_count == 0:
        return FrameResult(index, width, height, 0, detect_ms, None, None, None, None, None, None)

    best = faces[int(np.argmax(faces[:, 14]))]
    recognizer = runtime["recognizer"]
    started = time.perf_counter()
    aligned = recognizer.alignCrop(image, best)
    feature = recognizer.feature(aligned)
    embed_ms = (time.perf_counter() - started) * 1000
    embedding_dim = int(feature.shape[-1])

    started = time.perf_counter()
    live, label = _anti_spoof(image, best[:4], runtime["antispoof"])
    antispoof_ms = (time.perf_counter() - started) * 1000
    return FrameResult(
        index,
        width,
        height,
        face_count,
        detect_ms,
        embed_ms,
        antispoof_ms,
        embedding_dim,
        live,
        label,
        None,
    )


def _anti_spoof(image: np.ndarray, bbox: np.ndarray, net: Any) -> tuple[float, str]:
    height, width = image.shape[:2]
    left, top, right, bottom = expanded_box(
        width,
        height,
        (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])),
        CROP_SCALE,
    )
    crop = image[top : bottom + 1, left : right + 1]
    if crop.size == 0:
        return 0.0, "empty_crop"
    face = cv2.resize(crop, (80, 80)).astype(np.float32)
    blob = np.transpose(face, (2, 0, 1))[None, ...]
    net.setInput(blob)
    output = net.forward()
    scores = _softmax(output[0])
    label_index = int(np.argmax(scores))
    label = LABELS[label_index] if label_index < len(LABELS) else str(label_index)
    return float(scores[LIVE_CLASS]), label


def _softmax(values: np.ndarray) -> np.ndarray:
    shifted = np.exp(values - np.max(values))
    return shifted / np.sum(shifted)


def _round(value: float | None, digits: int = 1) -> float | None:
    if value is None:
        return None
    return round(value, digits)
