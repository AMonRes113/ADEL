from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any, Dict

import numpy as np

class Vocabulario:

    def __init__(self, dim: int, seed: int = 42):

        self.dim = dim
        self.embeddings: Dict[str, np.ndarray] = {}
        self.freq = Counter()
        self.rng = np.random.default_rng(seed)

    def get_embedding(self, token: str):

        token = token.lower()
        self.freq[token] += 1

        if token not in self.embeddings:
            scale = np.sqrt(2.0 / self.dim)
            self.embeddings[token] = self.rng.normal(0, scale, self.dim)

        return self.embeddings[token]

    def tokenizar(self, texto: str):
        return re.findall(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ0-9_]+", texto.lower())

    def codificar_texto(self, texto: str):

        tokens = self.tokenizar(texto)

        if not tokens:
            return np.zeros(self.dim)

        elementos = list(tokens)

        for i in range(len(tokens) - 1):
            elementos.append(f"{tokens[i]}_{tokens[i+1]}")

        elementos = elementos[:32]

        vectores = [self.get_embedding(t) for t in elementos]
        pesos = np.linspace(1.0, 0.35, len(vectores))
        vector = np.average(vectores, axis=0, weights=pesos)

        return vector.astype(np.float32)


class CodificadorUniversal:

    def __init__(self, dim: int, seed: int = 42):
        self.dim = dim
        self.vocab = Vocabulario(dim, seed)

    def normalizar_vector(self, vector):

        vector = np.asarray(vector, dtype=np.float32).flatten()

        if len(vector) < self.dim:
            vector = np.pad(vector, (0, self.dim - len(vector)))
        else:
            vector = vector[:self.dim]

        norma = np.linalg.norm(vector)

        if norma > 1e-8:
            vector = vector / norma

        return vector

    def codificar(self, entrada: Any):

        if isinstance(entrada, dict):

            features = []

            for key in sorted(entrada.keys()):

                value = entrada[key]

                if isinstance(value, (int, float)):
                    features.append(float(value))
                else:
                    texto = f"{key}:{value}"
                    h = hashlib.sha256(texto.encode()).digest()
                    features.extend(b / 255.0 for b in h[:8])

            return self.normalizar_vector(features)

        if isinstance(entrada, str):
            return self.normalizar_vector(self.vocab.codificar_texto(entrada))

        if isinstance(entrada, (list, tuple, np.ndarray)):
            return self.normalizar_vector(entrada)

        if isinstance(entrada, (int, float)):
            return self.normalizar_vector([float(entrada)])

        return np.zeros(self.dim, dtype=np.float32)

