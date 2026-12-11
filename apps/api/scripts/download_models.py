#!/usr/bin/env python3
"""Download pinned ONNX face models and check SHA-256. Does not commit the files."""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

# Allow `python scripts/download_models.py` from apps/api.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import models_dir  # noqa: E402
from app.face.catalog import MODELS  # noqa: E402


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "kera-facelog-model-fetch"})
    with urllib.request.urlopen(request, timeout=120) as response:
        dest.write_bytes(response.read())


def ensure_models() -> None:
    folder = models_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for model in MODELS:
        dest = folder / model.filename
        if dest.is_file() and sha256_file(dest) == model.sha256:
            print(f"ok {model.name} {dest.name}")
            continue
        print(f"download {model.name}")
        partial = dest.with_suffix(dest.suffix + ".partial")
        download(model.url, partial)
        digest = sha256_file(partial)
        if digest != model.sha256:
            partial.unlink(missing_ok=True)
            raise SystemExit(f"sha256 mismatch for {model.name}: {digest}")
        partial.replace(dest)
        print(f"saved {model.name} {digest}")


if __name__ == "__main__":
    ensure_models()
