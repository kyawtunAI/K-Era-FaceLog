"""Pinned face-model files. Downloaded at build time, never committed."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelFile:
    name: str
    filename: str
    url: str
    sha256: str


# Commit SHAs pin the bytes. Hashes were computed from those URLs.
MODELS: tuple[ModelFile, ...] = (
    ModelFile(
        name="yunet",
        filename="face_detection_yunet_2023mar.onnx",
        url=(
            "https://media.githubusercontent.com/media/opencv/opencv_zoo/"
            "48b10fa505aeb51fbd127fc60a5c660040e823b7/"
            "models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
        ),
        sha256="8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    ModelFile(
        name="sface",
        filename="face_recognition_sface_2021dec.onnx",
        url=(
            "https://media.githubusercontent.com/media/opencv/opencv_zoo/"
            "48b10fa505aeb51fbd127fc60a5c660040e823b7/"
            "models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
        ),
        sha256="0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
    ModelFile(
        name="minifasnet_v2",
        filename="2.7_80x80_MiniFASNetV2.onnx",
        url=(
            "https://raw.githubusercontent.com/QingHeYang/Silent-Face-Anti-Spoofing-onnx/"
            "584d4421d7ac42c59e640796f46e886b0095367a/"
            "onnx/2.7_80x80_MiniFASNetV2.onnx"
        ),
        sha256="0cbe5caec95c31de9d2ef845cb85407d76aecd1b6a2c0e343f7d35306bfbccb8",
    ),
)
