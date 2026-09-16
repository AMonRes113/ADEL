from __future__ import annotations

import json
import math
import os
import tempfile
import unicodedata
from typing import Any
from pathlib import Path

import numpy as np

def softmax(x: np.ndarray) -> np.ndarray:

    x = np.asarray(x)

    if x.ndim == 1:
        e = np.exp(x - np.max(x))
        return e / (np.sum(e) + 1e-12)

    e = np.exp(x - np.max(x, axis=1, keepdims=True))

    return e / (np.sum(e, axis=1, keepdims=True) + 1e-12)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:

    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)

    if na < 1e-12 or nb < 1e-12:
        return 0.0

    return float(np.dot(a, b) / (na * nb))


def relu(x):
    return np.maximum(0, x)


def relu_derivative(x):
    return (x > 0).astype(float)


def sigmoid(x):
    x = np.clip(x, -50, 50)
    return 1.0 / (1.0 + np.exp(-x))


def _sin_tildes(texto: str) -> str:
    """NUEVO EN V5.3. Normaliza tildes/diacríticos para comparar
    palabras clave sin depender de que el usuario escriba "cuánto"
    en vez de "cuanto" — en el uso real casi nadie tildea al
    escribir rápido, y antes eso hacía que ninguna regla de
    detección se activara."""

    forma = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in forma if not unicodedata.combining(c))


def _guardar_json_atomico(path: Path, data: Any, **json_kwargs) -> None:

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(
        dir=str(path.parent), prefix=path.name + ".", suffix=".tmp"
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, **json_kwargs)
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise

