from __future__ import annotations

import json
import hashlib
import os
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from ..utils import cosine_similarity, _guardar_json_atomico

class MemoriaEpisodica:

    def __init__(self, max_memories=5000):

        self.memories: List[Dict[str, Any]] = []
        self.max_memories = max_memories
        self._matrix: Optional[np.ndarray] = None
        self._dirty = True

    def _reconstruir_matriz(self):

        if not self.memories:
            self._matrix = None
        else:
            vecs = [np.asarray(m["vector"], dtype=float) for m in self.memories]
            mat = np.stack(vecs, axis=0)
            norms = np.linalg.norm(mat, axis=1, keepdims=True)
            norms[norms < 1e-12] = 1.0
            self._matrix = mat / norms

        self._dirty = False

    def agregar(self, vector, salida, entrada=None, respuesta=None,
                tarea="general", importancia=1.0, confianza=1.0):

        memory = {
            "vector": np.asarray(vector, dtype=float).tolist(),
            "salida": np.asarray(salida, dtype=float).tolist(),
            "entrada": entrada,
            "respuesta": respuesta,
            "tarea": tarea,
            "importancia": float(importancia),
            "frecuencia": 1,
            "confianza": float(confianza),
            "timestamp": time.time(),
            "hash": hashlib.sha256(np.asarray(vector).tobytes()).hexdigest()[:12]
        }

        self.memories.append(memory)
        self._dirty = True
        self.limpiar()

    def _pesos_no_similitud(self, memory):

        frecuencia = math.log1p(memory["frecuencia"])
        edad = time.time() - memory["timestamp"]
        recencia = math.exp(-edad / 86400.0 / 30.0)
        importancia = max(memory["importancia"], 0.1)

        return importancia * (1 + 0.1 * frecuencia) * (0.5 + 0.5 * recencia)

    def buscar(self, query_vector, top_k=5):

        if not self.memories:
            return []

        if self._dirty or self._matrix is None:
            self._reconstruir_matriz()

        q = np.asarray(query_vector, dtype=float)
        qn = np.linalg.norm(q)

        if qn < 1e-12:
            similitudes = np.zeros(len(self.memories))
        else:
            similitudes = self._matrix @ (q / qn)

        pesos = np.array([self._pesos_no_similitud(m) for m in self.memories])
        scores = similitudes * pesos

        k = min(top_k, len(self.memories))
        top_idx = np.argpartition(-scores, k - 1)[:k]
        top_idx = top_idx[np.argsort(-scores[top_idx])]

        encontrados = []

        for idx in top_idx:
            memory = self.memories[int(idx)]
            memory["frecuencia"] += 1
            encontrados.append({"score": float(scores[idx]), "memory": memory})

        return encontrados

    def limpiar(self):

        if len(self.memories) <= self.max_memories:
            return

        self.memories.sort(
            key=lambda m: m["importancia"] * (1 + m["frecuencia"] * 0.1),
            reverse=True
        )

        self.memories = self.memories[:self.max_memories]
        self._dirty = True

    def consolidar_memoria(self, umbral_similitud: float = 0.97) -> int:

        if len(self.memories) < 2:
            return 0

        self._reconstruir_matriz()

        n = len(self.memories)
        sims = self._matrix @ self._matrix.T
        eliminar = set()

        for i in range(n):
            if i in eliminar:
                continue
            for j in range(i + 1, n):
                if j in eliminar:
                    continue
                if sims[i, j] >= umbral_similitud:
                    self.memories[i]["frecuencia"] += self.memories[j]["frecuencia"]
                    self.memories[i]["importancia"] = max(
                        self.memories[i]["importancia"], self.memories[j]["importancia"]
                    )
                    eliminar.add(j)

        if eliminar:
            self.memories = [m for idx, m in enumerate(self.memories) if idx not in eliminar]
            self._dirty = True

        return len(eliminar)

    def save(self, path):
        _guardar_json_atomico(Path(path), self.memories, ensure_ascii=False)

    def load(self, path):

        if not os.path.exists(path):
            return

        with open(path, "r", encoding="utf-8") as f:
            self.memories = json.load(f)

        self._dirty = True

