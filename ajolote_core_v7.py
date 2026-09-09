from __future__ import annotations

import ast
import concurrent.futures
import hashlib
import json
import logging
import math
import os
import re
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from html.parser import HTMLParser
from pathlib import Path
from collections import Counter
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

import numpy as np

try:
    import sympy as sp
except ImportError:
    sp = None


# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger("ajolote")

if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("[%(levelname)s] %(message)s")
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


# ============================================================
# CONFIGURACIÓN
# ============================================================

DEFAULT_CONFIG = {
    "seed": 42,

    "dim_input": 128,
    "dim_hidden": [256, 128],
    "dim_output": 128,

    "learning_rate": 0.001,

    "beta1": 0.9,
    "beta2": 0.999,
    "eps": 1e-8,

    "gradient_clip": 1.0,

    "batch_size": 32,

    "router_hidden": 64,

    "confidence_threshold": 0.60,

    "assistant_name": "Ajolote",
    "system_personality": (
        "Eres Ajolote, un asistente local experimental. "
        "Responde en español de forma clara, natural y útil. "
        "Tienes memoria de conversaciones pasadas y herramientas "
        "para matemáticas y electrónica. No inventes recuerdos ni "
        "afirmes haber hecho acciones que no realizaste. "
        "Si no sabes algo, dilo directamente."
    ),

    "ollama": {
        "enabled": True,
        "base_url": "http://127.0.0.1:11434",
        "model": "llama3.1:8b",
        "timeout": 90,
        # MEJORA V5.1: timeout corto solo para el chequeo de "¿está
        # vivo el servidor?" — separado del timeout de generación.
        "ping_timeout": 2,
        # MEJORA V5.1: cuánto tiempo confiar en el último resultado
        # de disponibilidad antes de volver a chequear. Evita pagar
        # una llamada de red extra en cada mensaje.
        "availability_cache_seconds": 15,
        "temperature": 0.55,
        "num_predict": 220,
        "keep_alive": "10m",
        "stream": True,
    },

    # MEJORA V5.1: cuántos turnos (usuario+asistente) recientes se
    # mandan siempre al modelo, independientemente de qué tan
    # similares sean a la memoria episódica.
    "conversation_history_turns": 10,

    # Memoria conversacional V6: recuperación híbrida y aprendizaje de correcciones.
    "memory_retrieval_top_k": 8,
    "memory_min_score": 0.18,
    "auto_learn_conversation": True,
    "correction_importance": 2.5,
    "math_cache_size": 512,

    # NUEVO EN V5.2: conector web (scraping + RSS, sin API keys).
    "web": {
        "enabled": True,
        "user_agent": "Mozilla/5.0 (AjoloteCore/5.2; +local-assistant)",
        "timeout": 8,
        "max_resultados_busqueda": 5,
        # cuánto se confía en un resultado ya buscado antes de
        # volver a golpear la red por la misma consulta
        "cache_ttl_seconds": 300,
        # tamaño máximo de página que se descarga, para no colgarse
        # con archivos gigantes
        "max_bytes_pagina": 1_500_000,
    },

    "max_memories": 5000,
    "working_memory_size": 8,

    "consolidation_similarity": 0.97,

    "checkpoint_every": 500,

    "paths": {
        "brain": "brain",
        "memory": "memory",
        "plugins": "plugins",
        "logs": "logs"
    }
}

_REQUIRED_NUMERIC_KEYS = [
    "dim_input", "dim_output", "learning_rate",
    "beta1", "beta2", "eps", "gradient_clip",
    "batch_size", "router_hidden", "confidence_threshold",
]


def cargar_config(path: str = "config.json") -> Dict[str, Any]:

    if not os.path.exists(path):
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        return cfg

    with open(path, "r", encoding="utf-8") as f:
        user_cfg = json.load(f)

    cfg = json.loads(json.dumps(DEFAULT_CONFIG))

    for key, value in user_cfg.items():
        if isinstance(value, dict) and key in cfg and isinstance(cfg[key], dict):
            cfg[key].update(value)
        else:
            cfg[key] = value

    _validar_config(cfg)

    return cfg


def _validar_config(cfg: Dict[str, Any]) -> None:

    for key in _REQUIRED_NUMERIC_KEYS:
        if key not in cfg or not isinstance(cfg[key], (int, float)):
            raise ValueError(f"config.json inválido: '{key}' debe ser numérico")

    if not isinstance(cfg.get("dim_hidden"), list) or not cfg["dim_hidden"]:
        raise ValueError("config.json inválido: 'dim_hidden' debe ser una lista no vacía")

    if cfg["dim_input"] <= 0 or cfg["dim_output"] <= 0:
        raise ValueError("dim_input y dim_output deben ser > 0")


# ============================================================
# UTILIDADES
# ============================================================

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


# ============================================================
# VOCABULARIO / CODIFICADOR
# ============================================================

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


# ============================================================
# CODIFICADOR UNIVERSAL
# ============================================================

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


# ============================================================
# OPTIMIZADOR ADAM
# ============================================================

class Adam:

    def __init__(self, shape_w, shape_b, beta1=0.9, beta2=0.999, eps=1e-8):

        self.beta1 = beta1
        self.beta2 = beta2
        self.eps = eps

        self.mW = np.zeros(shape_w)
        self.vW = np.zeros(shape_w)
        self.mb = np.zeros(shape_b)
        self.vb = np.zeros(shape_b)

        self.t = 0

    def step(self, W, b, grad_W, grad_b, lr):

        self.t += 1

        self.mW = self.beta1 * self.mW + (1 - self.beta1) * grad_W
        self.vW = self.beta2 * self.vW + (1 - self.beta2) * (grad_W ** 2)
        self.mb = self.beta1 * self.mb + (1 - self.beta1) * grad_b
        self.vb = self.beta2 * self.vb + (1 - self.beta2) * (grad_b ** 2)

        mW_hat = self.mW / (1 - self.beta1 ** self.t)
        vW_hat = self.vW / (1 - self.beta2 ** self.t)
        mb_hat = self.mb / (1 - self.beta1 ** self.t)
        vb_hat = self.vb / (1 - self.beta2 ** self.t)

        W -= lr * (mW_hat / (np.sqrt(vW_hat) + self.eps))
        b -= lr * (mb_hat / (np.sqrt(vb_hat) + self.eps))


# ============================================================
# CAPA NEURONAL
# ============================================================

class Linear:

    def __init__(self, in_dim: int, out_dim: int, name: str, cfg: Dict[str, Any]):

        self.name = name
        scale = np.sqrt(2.0 / in_dim)

        self.W = np.random.randn(in_dim, out_dim) * scale
        self.b = np.zeros((1, out_dim))

        self.adam = Adam(self.W.shape, self.b.shape, cfg["beta1"], cfg["beta2"], cfg["eps"])

        self.last_x = None
        self.last_z = None

    def forward(self, x):
        self.last_x = x
        self.last_z = x @ self.W + self.b
        return self.last_z

    def backward(self, grad_out, lr, clip):

        grad_W = self.last_x.T @ grad_out
        grad_b = np.sum(grad_out, axis=0, keepdims=True)

        norm = np.linalg.norm(grad_W)
        if norm > clip:
            grad_W *= clip / (norm + 1e-12)

        norm_b = np.linalg.norm(grad_b)
        if norm_b > clip:
            grad_b *= clip / (norm_b + 1e-12)

        old_W = self.W.copy()
        self.adam.step(self.W, self.b, grad_W, grad_b, lr)
        grad_input = grad_out @ old_W.T

        return grad_input

    def save(self):
        return {
            "W": self.W.tolist(), "b": self.b.tolist(),
            "mW": self.adam.mW.tolist(), "vW": self.adam.vW.tolist(),
            "mb": self.adam.mb.tolist(), "vb": self.adam.vb.tolist(),
            "t": self.adam.t
        }

    def load(self, data):
        self.W = np.array(data["W"], dtype=float)
        self.b = np.array(data["b"], dtype=float)
        self.adam.mW = np.array(data["mW"], dtype=float)
        self.adam.vW = np.array(data["vW"], dtype=float)
        self.adam.mb = np.array(data["mb"], dtype=float)
        self.adam.vb = np.array(data["vb"], dtype=float)
        self.adam.t = int(data["t"])


# ============================================================
# CEREBRO NEURONAL
# ============================================================

class Brain:

    def __init__(self, cfg):

        self.cfg = cfg
        dims = [cfg["dim_input"]] + cfg["dim_hidden"] + [cfg["dim_output"]]
        self.layers = [
            Linear(dims[i], dims[i + 1], f"L{i}", cfg) for i in range(len(dims) - 1)
        ]

    def forward(self, x):

        if x.ndim == 1:
            x = x[None, :]

        out = x

        for i, layer in enumerate(self.layers):

            z = layer.forward(out)

            if i == len(self.layers) - 1:
                out = z
            else:
                out = relu(z)
                layer.activation = out

        return out

    def train_batch(self, X, Y, lr, clip):

        X = np.asarray(X)
        Y = np.asarray(Y)

        prediction = self.forward(X)
        error = prediction - Y
        loss = float(np.mean(error ** 2))

        grad = 2.0 * error / X.shape[0]

        for i in reversed(range(len(self.layers))):

            layer = self.layers[i]

            if i != len(self.layers) - 1:
                grad = grad * relu_derivative(layer.last_z)

            grad = layer.backward(grad, lr, clip)

        return loss


# ============================================================
# ROUTER
# ============================================================

class Router:

    TAREAS = ["electronica", "matematica", "lenguaje", "memoria", "creatividad", "general"]

    def __init__(self, dim, cfg):

        self.dim = dim
        self.hidden = cfg["router_hidden"]

        self.W1 = np.random.randn(dim, self.hidden) * 0.05
        self.b1 = np.zeros((1, self.hidden))
        self.W2 = np.random.randn(self.hidden, len(self.TAREAS)) * 0.05
        self.b2 = np.zeros((1, len(self.TAREAS)))

        self.adam1 = Adam(self.W1.shape, self.b1.shape, cfg["beta1"], cfg["beta2"], cfg["eps"])
        self.adam2 = Adam(self.W2.shape, self.b2.shape, cfg["beta1"], cfg["beta2"], cfg["eps"])

    def reglas(self, entrada):

        if isinstance(entrada, dict):
            keys = set(str(k).lower() for k in entrada.keys())
            if keys & {"v", "r", "i", "p", "voltaje", "resistencia", "corriente", "potencia"}:
                return "electronica"

        if isinstance(entrada, str):

            texto = _sin_tildes(entrada.lower())

            if any(p in texto for p in [
                "cuanto", "calcula", "resolver", "suma", "resta",
                "multiplica", "divide", "ecuacion", "derivada", "porcentaje"
            ]):
                return "matematica"

            if any(p in texto for p in ["recuerda", "recordar", "antes", "memoria", "te dije"]):
                return "memoria"

            if any(p in texto for p in ["inventa", "crea", "imagina", "disena", "historia", "idea"]):
                return "creatividad"

        return None

    def predict(self, vector):

        x = np.asarray(vector, dtype=float).reshape(1, -1)
        h = relu(x @ self.W1 + self.b1)
        logits = h @ self.W2 + self.b2
        probs = softmax(logits)[0]
        idx = int(np.argmax(probs))

        return self.TAREAS[idx], float(probs[idx]), probs

    def route(self, entrada, vector):

        regla = self.reglas(entrada)
        tarea, conf, probs = self.predict(vector)

        if regla is not None:
            tarea = regla
            conf = max(conf, 0.90)

        return {"task": tarea, "confidence": float(conf), "probabilities": probs}

    def train(self, vector, target_task, lr=0.001):

        if target_task not in self.TAREAS:
            return 0.0

        x = np.asarray(vector).reshape(1, -1)
        y = np.zeros((1, len(self.TAREAS)))
        y[0, self.TAREAS.index(target_task)] = 1.0

        z1 = x @ self.W1 + self.b1
        h = relu(z1)
        logits = h @ self.W2 + self.b2
        probs = softmax(logits)

        loss = -np.sum(y * np.log(probs + 1e-12))

        grad2 = probs - y
        gW2 = h.T @ grad2
        gb2 = grad2

        grad_h = grad2 @ self.W2.T
        grad_z1 = grad_h * relu_derivative(z1)

        gW1 = x.T @ grad_z1
        gb1 = grad_z1

        self.adam2.step(self.W2, self.b2, gW2, gb2, lr)
        self.adam1.step(self.W1, self.b1, gW1, gb1, lr)

        return float(loss)

    def save(self):
        return {"W1": self.W1.tolist(), "b1": self.b1.tolist(), "W2": self.W2.tolist(), "b2": self.b2.tolist()}

    def load(self, data):
        self.W1 = np.array(data["W1"])
        self.b1 = np.array(data["b1"])
        self.W2 = np.array(data["W2"])
        self.b2 = np.array(data["b2"])


# ============================================================
# MEMORIA EPISÓDICA
# ============================================================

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


# ============================================================
# MEMORIA SEMÁNTICA
# ============================================================

class MemoriaSemantica:

    def __init__(self):
        self.nodes: Dict[str, Any] = {}
        self.relations: List[Dict[str, str]] = []
        self._relation_keys = set()

    def agregar_concepto(self, nombre, datos=None):

        if nombre not in self.nodes:
            self.nodes[nombre] = {"datos": datos or {}, "created": time.time()}
        elif datos:
            self.nodes[nombre]["datos"].update(datos)

    def relacionar(self, sujeto, relacion, objeto):

        self.agregar_concepto(sujeto)
        self.agregar_concepto(objeto)

        key = (sujeto, relacion, objeto)

        if key not in self._relation_keys:
            self._relation_keys.add(key)
            self.relations.append({"subject": sujeto, "relation": relacion, "object": objeto})

    def consultar(self, concepto):
        return [r for r in self.relations if r["subject"] == concepto or r["object"] == concepto]

    def save(self, path):
        data = {"nodes": self.nodes, "relations": self.relations}
        _guardar_json_atomico(Path(path), data, ensure_ascii=False, indent=2)

    def load(self, path):

        if not os.path.exists(path):
            return

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.nodes = data.get("nodes", {})
        self.relations = data.get("relations", [])
        self._relation_keys = {(r["subject"], r["relation"], r["object"]) for r in self.relations}


# ============================================================
# MEMORIA DE TRABAJO
# ============================================================

class MemoriaTrabajo:

    def __init__(self, max_items=8):
        self.max_items = max_items
        self.items: List[Dict[str, Any]] = []

    def agregar(self, texto):
        self.items.append({"texto": texto, "timestamp": time.time()})
        self.items = self.items[-self.max_items:]

    def contexto(self):
        return "\n".join(item["texto"] for item in self.items)


# ============================================================
# CONVERSACIÓN (historial real de turnos)
# ============================================================

class Conversacion:
    """NUEVO EN V5.1.

    MemoriaTrabajo (arriba) es un log de texto libre pensado para
    resúmenes; no basta para armar una conversación de tipo chat
    porque en V5.0 solo guardaba lo que decía el usuario, nunca lo
    que respondía Ajolote. Esta clase guarda el historial real,
    con rol, listo para mandarlo tal cual a la API de chat de un
    modelo local.
    """

    def __init__(self, max_turns: int = 6):
        self.max_turns = max_turns
        self.turnos: List[Dict[str, str]] = []

    def agregar_usuario(self, texto: str):
        self.turnos.append({"role": "user", "content": texto})
        self._recortar()

    def agregar_asistente(self, texto: str):
        self.turnos.append({"role": "assistant", "content": texto})
        self._recortar()

    def _recortar(self):
        # Se conservan los últimos N turnos (usuario+asistente cuentan
        # cada uno como un turno) para no inflar el prompt sin límite.
        self.turnos = self.turnos[-(self.max_turns * 2):]

    def mensajes(self) -> List[Dict[str, str]]:
        return list(self.turnos)

    def limpiar(self):
        self.turnos = []


# ============================================================
# MOTOR SIMBÓLICO
# ============================================================

class MotorSimbolico:

    @staticmethod
    def resolver_electricidad(V=None, R=None, I=None, P=None):

        resultado = {}

        if V is None and I is not None and R is not None:
            V = I * R
        if I is None and V is not None and R not in (None, 0):
            I = V / R
        if R is None and V is not None and I not in (None, 0):
            R = V / I
        if P is None and V is not None and I is not None:
            P = V * I

        if V is not None:
            resultado["V"] = V
        if R is not None:
            resultado["R"] = R
        if I is not None:
            resultado["I"] = I
        if P is not None:
            resultado["P"] = P

        return resultado

    @staticmethod
    def diagnosticar(V, R, I=None, P=None):

        resultado = MotorSimbolico.resolver_electricidad(V=V, R=R, I=I, P=P)
        R = resultado.get("R", R)
        P = resultado.get("P", P)

        if R is not None and R < 2:
            return {"falla": "CORTO", "confianza": 0.99, "datos": resultado}
        if P is not None and P > 25:
            return {"falla": "POTENCIA_ALTA", "confianza": 0.90, "datos": resultado}

        return {"falla": "NORMAL", "confianza": 0.95, "datos": resultado}


# ============================================================
# CALCULADORA SEGURA
# ============================================================

class CalculadoraError(Exception):
    pass


class MotorAlgebraico:
    """Motor matemático determinista V6.

    Separa el razonamiento simbólico del LLM: aritmética, álgebra,
    ecuaciones, simplificación, factorización, derivadas e integrales
    no dependen de la capacidad matemática del modelo generativo.
    """

    FUNCIONES = {
        "sqrt": lambda x: sp.sqrt(x),
        "abs": lambda x: sp.Abs(x),
        "sin": lambda x: sp.sin(x),
        "cos": lambda x: sp.cos(x),
        "tan": lambda x: sp.tan(x),
        "log": lambda x: sp.log(x),
        "ln": lambda x: sp.log(x),
        "exp": lambda x: sp.exp(x),
        "pi": sp.pi if sp is not None else None,
        "e": sp.E if sp is not None else None,
    }

    @staticmethod
    def _normalizar(texto: str) -> str:
        t = _sin_tildes(texto.strip().lower())
        t = t.replace("×", "*").replace("÷", "/").replace("−", "-")
        t = t.replace("^", "**")
        t = re.sub(r"\bpor\b", "*", t)
        t = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d|\()", "*", t)
        t = t.replace(",", ".")
        return t

    @classmethod
    def evaluar(cls, expresion: str):
        if sp is None:
            raise CalculadoraError("SymPy no está instalado")
        t = cls._normalizar(expresion)
        t = re.sub(r"^(cuanto es|calcula|resultado de)\s*", "", t)
        try:
            expr = sp.sympify(t, locals=cls.FUNCIONES)
            if expr.free_symbols:
                return sp.simplify(expr)
            return sp.N(expr, 12)
        except Exception as e:
            raise CalculadoraError(f"Expresión inválida: {e}") from e

    @classmethod
    def resolver_ecuacion(cls, texto: str):
        if sp is None:
            raise CalculadoraError("SymPy no está instalado")
        t = cls._normalizar(texto)
        t = re.sub(r"^(resuelve|resolver|soluciona|solucionar|calcula|encuentra)\s*", "", t)
        m = re.match(r"(.+?)\s*=\s*(.+)$", t)
        if not m:
            raise CalculadoraError("No encontré una ecuación con '='")
        izq, der = m.groups()
        nombres = sorted(set(re.findall(r"\b[a-zA-Z_]\w*\b", t)) - set(cls.FUNCIONES))
        if not nombres:
            raise CalculadoraError("No encontré una variable")
        simbolos = {n: sp.Symbol(n) for n in nombres}
        try:
            ecuacion = sp.Eq(sp.sympify(izq, locals={**cls.FUNCIONES, **simbolos}),
                             sp.sympify(der, locals={**cls.FUNCIONES, **simbolos}))
            soluciones = sp.solve(ecuacion, list(simbolos.values()), dict=True)
            return {str(k): sp.simplify(v) for sol in soluciones for k, v in sol.items()}
        except Exception as e:
            raise CalculadoraError(f"No pude resolver la ecuación: {e}") from e

    @classmethod
    def operar(cls, texto: str):
        if sp is None:
            raise CalculadoraError("Instala SymPy con: pip install sympy")
        t = cls._normalizar(texto)
        # Ecuación
        if "=" in t and not re.search(r"\b(es igual a)\b", t):
            return {"tipo": "ecuacion", "resultado": cls.resolver_ecuacion(t)}
        if re.search(r"\b(deriva|derivada|derivar)\b", t):
            expr = re.sub(r".*?\b(deriva|derivada|derivar)\b\s*(de)?\s*", "", t)
            var = sp.Symbol("x")
            return {"tipo": "derivada", "resultado": sp.simplify(sp.diff(sp.sympify(expr, locals=cls.FUNCIONES), var))}
        if re.search(r"\b(integra|integral|integrar)\b", t):
            expr = re.sub(r".*?\b(integra|integral|integrar)\b\s*(de)?\s*", "", t)
            var = sp.Symbol("x")
            return {"tipo": "integral", "resultado": sp.integrate(sp.sympify(expr, locals=cls.FUNCIONES), var)}
        if re.search(r"\b(factoriza|factorizar|factorizacion)\b", t):
            expr = re.sub(r".*?\b(factoriza|factorizar|factorizacion)\b\s*", "", t)
            return {"tipo": "factorizacion", "resultado": sp.factor(sp.sympify(expr, locals=cls.FUNCIONES))}
        if re.search(r"\b(simplifica|simplificar|simplificacion)\b", t):
            expr = re.sub(r".*?\b(simplifica|simplificar|simplificacion)\b\s*", "", t)
            return {"tipo": "simplificacion", "resultado": sp.simplify(sp.sympify(expr, locals=cls.FUNCIONES))}
        return {"tipo": "aritmetica", "resultado": cls.evaluar(t)}


class Calculadora:
    """Compatibilidad con la API anterior, ahora delegando en SymPy."""
    @classmethod
    def evaluar(cls, expresion: str):
        resultado = MotorAlgebraico.operar(expresion)
        return resultado["resultado"]


# ============================================================
# SISTEMA DE HERRAMIENTAS
# ============================================================

class Herramientas:

    def __init__(self):
        self.tools: Dict[str, Dict[str, Any]] = {}

    def registrar(self, nombre: str, funcion: Callable, descripcion: str = "", tarea: str = "general"):
        self.tools[nombre] = {"funcion": funcion, "descripcion": descripcion, "tarea": tarea}

    def ejecutar(self, nombre, *args, **kwargs):
        if nombre not in self.tools:
            raise KeyError(f"Herramienta desconocida: {nombre}")
        return self.tools[nombre]["funcion"](*args, **kwargs)

    def listar(self):
        return {
            nombre: {"descripcion": data["descripcion"], "tarea": data["tarea"]}
            for nombre, data in self.tools.items()
        }


# ============================================================
# CACHÉ TTL (para no repetir peticiones de red innecesarias)
# ============================================================

class CacheTTL:
    """NUEVO EN V5.2. Caché en memoria con expiración simple. No es
    para ahorrar cómputo (como consolidar_memoria) sino para ahorrar
    LATENCIA DE RED: si alguien pregunta lo mismo dos veces seguidas,
    la segunda vez debe sentirse instantánea."""

    def __init__(self, ttl_seconds: float = 300):
        self.ttl_seconds = ttl_seconds
        self._datos: Dict[str, Tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, clave: str):
        with self._lock:
            entrada = self._datos.get(clave)
            if entrada is None:
                return None
            ts, valor = entrada
            if (time.time() - ts) > self.ttl_seconds:
                del self._datos[clave]
                return None
            return valor

    def set(self, clave: str, valor: Any):
        with self._lock:
            self._datos[clave] = (time.time(), valor)


# ============================================================
# EXTRACCIÓN DE TEXTO DESDE HTML (sin BeautifulSoup)
# ============================================================

class _ExtractorTexto(HTMLParser):
    """Parser HTML mínimo de la librería estándar: descarta
    <script>/<style>/<nav>/<footer> y va acumulando el texto visible
    de las demás etiquetas. No es tan preciso como trafilatura o
    BeautifulSoup, pero no añade dependencias externas."""

    ETIQUETAS_IGNORADAS = {"script", "style", "nav", "footer", "noscript", "svg"}

    def __init__(self):
        super().__init__()
        self._ignorando = 0
        self._piezas: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.ETIQUETAS_IGNORADAS:
            self._ignorando += 1

    def handle_endtag(self, tag):
        if tag in self.ETIQUETAS_IGNORADAS and self._ignorando > 0:
            self._ignorando -= 1

    def handle_data(self, data):
        if self._ignorando == 0:
            texto = data.strip()
            if texto:
                self._piezas.append(texto)

    def texto(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._piezas)).strip()


def _extraer_texto_html(html: str, max_chars: int = 4000) -> str:
    parser = _ExtractorTexto()
    try:
        parser.feed(html)
    except Exception:
        pass
    return parser.texto()[:max_chars]


# ============================================================
# CONECTOR WEB (scraping + RSS/Atom, sin API keys)
# ============================================================

class ConectorWeb:
    """NUEVO EN V5.2.

    Dos métodos de obtener datos frescos, ninguno usa una API con
    key:

      - buscar_duckduckgo(): scraping de la versión HTML "lite" de
        DuckDuckGo. No requiere key ni cuota, pero depende de que
        DuckDuckGo no cambie su HTML — es el trade-off normal del
        scraping frente a una API.

      - leer_feed(): lee un RSS/Atom con xml.etree (estándar). Es el
        método MÁS rápido y estable de los dos para "qué hay de
        nuevo en X sitio" porque el feed ya viene estructurado — no
        hay que adivinar qué parte del HTML es el contenido.

      - fetch_texto(): descarga una URL cualquiera y extrae el texto
        legible, para cuando el usuario (o el propio modelo) ya sabe
        qué página quiere leer.

      - fetch_muchos(): dispara varias descargas EN PARALELO con un
        ThreadPoolExecutor. Como esperar una respuesta HTTP es I/O
        (no CPU), lanzar 5 peticiones a la vez tarda casi lo mismo
        que lanzar 1 — esto es lo que realmente hace que "buscar en
        varias fuentes" se sienta rápido.

    Todo pasa por una CacheTTL compartida: la misma consulta o URL
    pedida dos veces dentro de `cache_ttl_seconds` no vuelve a tocar
    la red.
    """

    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        web_cfg = cfg.get("web", {})
        self.cache = CacheTTL(web_cfg.get("cache_ttl_seconds", 300))

    def _cfg(self):
        return self.cfg.get("web", {})

    def _headers(self):
        return {"User-Agent": self._cfg().get("user_agent", "AjoloteCore/5.2")}

    def _get(self, url: str) -> Optional[str]:
        """GET crudo con límite de tamaño y manejo de errores. Nunca
        lanza excepción hacia el llamador: si algo falla, None."""

        web_cfg = self._cfg()

        if not web_cfg.get("enabled", True):
            return None

        try:
            req = urllib.request.Request(url, headers=self._headers(), method="GET")
            with urllib.request.urlopen(req, timeout=web_cfg.get("timeout", 8)) as resp:
                limite = web_cfg.get("max_bytes_pagina", 1_500_000)
                cuerpo = resp.read(limite)
                charset = resp.headers.get_content_charset() or "utf-8"
                return cuerpo.decode(charset, errors="replace")
        except Exception as exc:
            logger.debug("ConectorWeb: fallo al pedir %s -> %s", url, exc)
            return None

    # --------------------------------------------------------
    # BÚSQUEDA (scraping)
    # --------------------------------------------------------

    def buscar_duckduckgo(self, consulta: str, k: Optional[int] = None) -> List[Dict[str, str]]:

        k = k or self._cfg().get("max_resultados_busqueda", 5)
        clave_cache = f"buscar::{consulta}::{k}"

        cacheado = self.cache.get(clave_cache)
        if cacheado is not None:
            return cacheado

        url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": consulta})
        html = self._get(url)

        if not html:
            return []

        # DuckDuckGo HTML (versión "lite") marca cada resultado con
        # la clase result__a para el título+link y result__snippet
        # para el resumen. Es scraping por texto/regex a propósito,
        # para no depender de BeautifulSoup.
        patron = re.compile(
            r'result__a"[^>]*href="(?P<url>[^"]+)"[^>]*>(?P<titulo>.*?)</a>.*?'
            r'result__snippet"[^>]*>(?P<snippet>.*?)</a>',
            re.DOTALL,
        )

        resultados = []

        for m in patron.finditer(html):

            titulo = re.sub(r"<[^>]+>", "", m.group("titulo")).strip()
            snippet = re.sub(r"<[^>]+>", "", m.group("snippet")).strip()
            href = m.group("url")

            # DuckDuckGo envuelve los links en una redirección propia
            # (/l/?uddg=<url real>) — se desenvuelve para dar el link
            # real en vez del de redirección.
            if "uddg=" in href:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                href = qs.get("uddg", [href])[0]

            if titulo and href:
                resultados.append({"titulo": titulo, "url": href, "snippet": snippet})

            if len(resultados) >= k:
                break

        self.cache.set(clave_cache, resultados)
        return resultados

    # --------------------------------------------------------
    # FEEDS RSS / ATOM
    # --------------------------------------------------------

    def leer_feed(self, url: str, limite: int = 5) -> List[Dict[str, str]]:

        clave_cache = f"feed::{url}::{limite}"

        cacheado = self.cache.get(clave_cache)
        if cacheado is not None:
            return cacheado

        crudo = self._get(url)
        if not crudo:
            return []

        try:
            root = ET.fromstring(crudo)
        except ET.ParseError as exc:
            logger.debug("ConectorWeb: feed inválido %s -> %s", url, exc)
            return []

        items = []

        # RSS 2.0: <rss><channel><item>...
        for item in root.findall(".//item")[:limite]:
            items.append({
                "titulo": (item.findtext("title") or "").strip(),
                "url": (item.findtext("link") or "").strip(),
                "fecha": (item.findtext("pubDate") or "").strip(),
            })

        # Atom: <feed><entry><link href="..."/>...
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall(".//atom:entry", ns)[:limite]:
                link_el = entry.find("atom:link", ns)
                items.append({
                    "titulo": (entry.findtext("atom:title", default="", namespaces=ns) or "").strip(),
                    "url": link_el.get("href") if link_el is not None else "",
                    "fecha": (entry.findtext("atom:updated", default="", namespaces=ns) or "").strip(),
                })

        self.cache.set(clave_cache, items)
        return items

    # --------------------------------------------------------
    # PÁGINA ESPECÍFICA
    # --------------------------------------------------------

    def fetch_texto(self, url: str, max_chars: int = 4000) -> Optional[str]:

        clave_cache = f"pagina::{url}::{max_chars}"

        cacheado = self.cache.get(clave_cache)
        if cacheado is not None:
            return cacheado

        html = self._get(url)
        if not html:
            return None

        texto = _extraer_texto_html(html, max_chars)
        self.cache.set(clave_cache, texto)
        return texto

    # --------------------------------------------------------
    # CONCURRENCIA: varias fuentes en paralelo
    # --------------------------------------------------------

    def fetch_muchos(self, urls: List[str], max_chars: int = 2000,
                      max_workers: int = 6) -> Dict[str, Optional[str]]:
        """Descarga varias URLs EN PARALELO. Esto es lo que hace la
        diferencia de velocidad real: 5 páginas secuenciales pueden
        tardar 5x el timeout de red; en paralelo tardan ~1x."""

        resultados: Dict[str, Optional[str]] = {}

        if not urls:
            return resultados

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futuros = {pool.submit(self.fetch_texto, u, max_chars): u for u in urls}

            for futuro in concurrent.futures.as_completed(futuros):
                u = futuros[futuro]
                try:
                    resultados[u] = futuro.result()
                except Exception as exc:
                    logger.debug("ConectorWeb: fallo en fetch_muchos para %s -> %s", u, exc)
                    resultados[u] = None

        return resultados


# ============================================================
# GENERADOR LOCAL DE TEXTO (Ollama)
# ============================================================

class GeneradorLocal:
    """Conector con Ollama, reescrito en V5.1.

    El modelo generativo se usa SOLO para conversación abierta.
    El router, la memoria y los motores simbólicos siguen siendo
    responsabilidad de Ajolote Core.

    Cambios V5.1:
      - Usa /api/chat (mensajes con rol) en vez de /api/generate
        (un solo prompt de texto plano).
      - disponible() cachea su resultado durante
        `availability_cache_seconds` en vez de golpear la red en
        cada mensaje, y usa un timeout de ping corto y separado
        del timeout de generación.
      - generar_stream() entrega el texto en pedazos, para que la
        terminal pueda imprimirlo en vivo.
      - Nunca deja que una excepción de red se propague hacia
        AjoloteCore: siempre devuelve None en vez de texto cuando
        algo falla, para que el llamador decida el mensaje de
        degradación.
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self._ultimo_chequeo = 0.0
        self._ultimo_estado = False

    def _base_url(self):
        return self.cfg.get("ollama", {}).get("base_url", "http://127.0.0.1:11434").rstrip("/")

    def disponible(self, forzar: bool = False) -> bool:

        ollama_cfg = self.cfg.get("ollama", {})

        if not ollama_cfg.get("enabled", True):
            return False

        ahora = time.time()
        cooldown = ollama_cfg.get("availability_cache_seconds", 15)

        if not forzar and (ahora - self._ultimo_chequeo) < cooldown:
            return self._ultimo_estado

        try:
            req = urllib.request.Request(self._base_url() + "/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=ollama_cfg.get("ping_timeout", 2)) as response:
                self._ultimo_estado = (response.status == 200)
        except Exception:
            self._ultimo_estado = False

        self._ultimo_chequeo = ahora
        return self._ultimo_estado

    def _payload(self, mensajes: List[Dict[str, str]], stream: bool) -> Dict[str, Any]:

        ollama_cfg = self.cfg.get("ollama", {})

        return {
            "model": ollama_cfg.get("model", "llama3.1:8b"),
            "messages": mensajes,
            "stream": stream,
            "options": {
                "temperature": ollama_cfg.get("temperature", 0.7),
                "num_predict": ollama_cfg.get("num_predict", 220),
            },
            "keep_alive": ollama_cfg.get("keep_alive", "10m"),
        }

    def generar(self, mensajes: List[Dict[str, str]]) -> Optional[str]:
        """Versión sin streaming: junta todo el texto y lo devuelve
        de una vez. Útil para llamadas que no van a una terminal
        interactiva (por ejemplo, una futura API)."""

        piezas = list(self.generar_stream(mensajes))

        if not piezas:
            return None

        return "".join(piezas).strip() or None

    def generar_stream(self, mensajes: List[Dict[str, str]]) -> Iterator[str]:
        """Generador que entrega fragmentos de texto a medida que
        Ollama los produce. Si algo falla, simplemente no entrega
        nada (iterador vacío) — el llamador debe tratar "sin texto"
        como "el modelo no respondió", nunca como una excepción que
        tumbe la conversación."""

        ollama_cfg = self.cfg.get("ollama", {})

        if not ollama_cfg.get("enabled", True):
            return

        if not self.disponible():
            logger.debug("Ollama no disponible (chequeo cacheado); se omite generación.")
            return

        try:
            body = json.dumps(self._payload(mensajes, stream=True)).encode("utf-8")
            req = urllib.request.Request(
                self._base_url() + "/api/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            with urllib.request.urlopen(req, timeout=ollama_cfg.get("timeout", 90)) as response:
                for linea in response:
                    linea = linea.strip()
                    if not linea:
                        continue
                    try:
                        evento = json.loads(linea.decode("utf-8"))
                    except json.JSONDecodeError:
                        continue

                    fragmento = evento.get("message", {}).get("content")
                    if fragmento:
                        yield fragmento

                    if evento.get("done"):
                        break

        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            logger.debug("Generador local falló durante la generación: %s", exc)
            # Marca el servicio como no disponible para que el próximo
            # mensaje no vuelva a esperar el timeout completo.
            self._ultimo_estado = False
            self._ultimo_chequeo = time.time()
            return


# ============================================================
# MEMORIA HÍBRIDA V6 + CACHÉ MATEMÁTICA
# ============================================================

class CacheLRU:
    def __init__(self, max_size=512):
        self.max_size = max(16, int(max_size))
        self.data = {}
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            if key not in self.data:
                return None
            value = self.data.pop(key)
            self.data[key] = value
            return value

    def set(self, key, value):
        with self.lock:
            self.data.pop(key, None)
            self.data[key] = value
            while len(self.data) > self.max_size:
                self.data.pop(next(iter(self.data)))


class MemoriaConversacionalV6:
    """Aprende de cada turno y da prioridad a correcciones explícitas."""
    PATRON_CORRECCION = re.compile(
        r"\b(no,?|no es|eso esta mal|eso está mal|incorrecto|te equivocaste|\bcorreccion\b|\bcorrección\b|mejor dicho|en realidad|debe ser)\b",
        re.I,
    )

    def __init__(self, core):
        self.core = core

    def parece_correccion(self, texto):
        return isinstance(texto, str) and bool(self.PATRON_CORRECCION.search(_sin_tildes(texto)))

    def registrar_turno(self, entrada, respuesta, tarea="general", importancia=0.8):
        if not self.core.cfg.get("auto_learn_conversation", True):
            return
        if not isinstance(entrada, str) or not isinstance(respuesta, str):
            return
        vec_in = self.core.codificador.codificar(entrada)
        vec_out = self.core.codificador.codificar(respuesta)
        self.core.memoria_episodica.agregar(
            vec_in, vec_out, entrada=entrada, respuesta=respuesta,
            tarea=tarea, importancia=importancia, confianza=0.9,
        )

    def aprender_correccion(self, entrada, correccion):
        if not isinstance(entrada, str) or not isinstance(correccion, str):
            return
        # La corrección se almacena como conocimiento de alta importancia.
        self.registrar_turno(entrada, correccion, tarea="memoria", importancia=self.core.cfg.get("correction_importance", 2.5))


# ============================================================
# AJOLOTE CORE
# ============================================================

class AjoloteCore:

    VERSION = "7.0"

    def __init__(self, config_path="config.json"):

        self.cfg = cargar_config(config_path)

        seed = self.cfg["seed"]
        np.random.seed(seed)

        self.codificador = CodificadorUniversal(self.cfg["dim_input"], seed)
        self.brain = Brain(self.cfg)
        self.router = Router(self.cfg["dim_input"], self.cfg)

        self.memoria_episodica = MemoriaEpisodica(self.cfg["max_memories"])
        self.memoria_semantica = MemoriaSemantica()
        self.memoria_trabajo = MemoriaTrabajo(self.cfg["working_memory_size"])
        self.conversacion = Conversacion(self.cfg.get("conversation_history_turns", 6))

        self.herramientas = Herramientas()
        self.motor = MotorSimbolico()
        self.generador = GeneradorLocal(self.cfg)
        self.web = ConectorWeb(self.cfg)  # NUEVO EN V5.2
        self.math_cache = CacheLRU(self.cfg.get("math_cache_size", 512))
        self.memoria_conversacional = MemoriaConversacionalV6(self)
        self.respuesta_cache = CacheLRU(self.cfg.get("response_cache_size", 256))

        self.global_step = 0
        self.loss_history: List[float] = []

        self._lock = threading.Lock()

        self.inicializar_herramientas()

        logger.info("AJOLOTE CORE V%s inicializado", self.VERSION)

    def inicializar_herramientas(self):

        self.herramientas.registrar(
            "calculadora", Calculadora.evaluar, "Calcula expresiones matemáticas", "matematica"
        )
        self.herramientas.registrar(
            "ohm", self.motor.resolver_electricidad, "Resuelve la ley de Ohm", "electronica"
        )
        self.herramientas.registrar(
            "diagnostico_electronico", self.motor.diagnosticar, "Diagnostica un circuito", "electronica"
        )
        # NUEVO EN V5.2: herramientas de acceso web, para que también
        # se puedan invocar directamente (no solo vía el flujo RAG
        # automático de _conversar_impl).
        self.herramientas.registrar(
            "buscar_web", self.web.buscar_duckduckgo,
            "Busca en la web (scraping DuckDuckGo, sin API key)", "general"
        )
        self.herramientas.registrar(
            "leer_feed", self.web.leer_feed,
            "Lee un feed RSS/Atom y devuelve entradas recientes", "general"
        )
        self.herramientas.registrar(
            "leer_pagina", self.web.fetch_texto,
            "Descarga una URL y extrae su texto legible", "general"
        )

    def registrar_herramienta(self, nombre, funcion, descripcion="", tarea="general"):
        self.herramientas.registrar(nombre, funcion, descripcion, tarea)

    # NUEVO EN V5.3: patrón para detectar aritmética pura ("2+2",
    # "10 * 3", "(4+5)/2"...) SIN depender del router. El router es
    # una red neuronal recién inicializada hasta que se entrena con
    # aprender()/aprender_batch() — su confianza real es ~1/6 (puro
    # azar entre las 6 tareas) hasta entonces. Antes de este fix,
    # una expresión simple como "2+2" tenía que "adivinar" bien la
    # tarea para ir a la calculadora (rápida); si no, caía al
    # generador de lenguaje (lento, y a veces indisponible). Ahora
    # la aritmética pura se resuelve de forma determinista, siempre,
    # sin importar el estado del router.
    # V7: detecta matemáticas escritas directamente, sin exigir "dime"/"cuánto es".
    _PATRON_ARITMETICA = re.compile(r"^\s*[\d\s().,+\-*/%^]+[?!.]*\s*$")
    _PATRON_CONTENEDOR_MAT = re.compile(
        r"(?:cuanto|cuánto|calcula|resolver|resuelve|resultado|cuanto da|cuánto da)"
        r".*?([0-9xX_().,+\-*/%^=\s]+)[?!.]*$", re.I
    )

    def _extraer_expresion_matematica(self, texto: str):
        if not isinstance(texto, str):
            return None
        t = texto.strip()
        if not t:
            return None
        limpia = re.sub(r"[?!.]+$", "", t).strip()
        if self._PATRON_ARITMETICA.fullmatch(limpia):
            return limpia
        m = self._PATRON_CONTENEDOR_MAT.search(t)
        if m:
            expr = m.group(1).strip()
            if expr and re.search(r"\d|[xX]", expr) and re.search(r"[+\-*/%^=]", expr):
                return expr
        if re.search(r"\d\s+(?:por|entre)\s+\d", t, re.I):
            return re.sub(r"\bpor\b", "*", re.sub(r"\bentre\b", "/", t, flags=re.I), flags=re.I)
        return None

    def _es_aritmetica_pura(self, texto: str) -> bool:
        return self._extraer_expresion_matematica(texto) is not None

    def _intencion_rapida(self, texto):
        if not isinstance(texto, str):
            return None
        if self._extraer_expresion_matematica(texto) is not None:
            return "matematica"
        t = _sin_tildes(texto.lower()).strip()
        if t in {"hola", "hey", "buenas", "buenos dias", "buenas tardes", "buenas noches"}:
            return "lenguaje"
        if any(k in t for k in ("recuerda", "recuerdas", "que te dije", "que sabes de mi", "memoria")):
            return "memoria"
        return None

    def pensar(self, entrada):

        fast_task = self._intencion_rapida(entrada)
        vector = self.codificador.codificar(entrada)
        if fast_task is not None:
            ruta = {"task": fast_task, "confidence": 0.995, "probabilities": {fast_task: 0.995}}
        else:
            ruta = self.router.route(entrada, vector)

        recuerdos = self.memoria_episodica.buscar(vector, top_k=self.cfg.get("memory_retrieval_top_k", 8))
        # Reordenamiento léxico: evita que dos frases con vectores aleatorios
        # parezcan iguales y mejora memoria conversacional.
        if isinstance(entrada, str) and recuerdos:
            q_tokens = set(self.codificador.vocab.tokenizar(_sin_tildes(entrada)))
            for item in recuerdos:
                mem_text = str(item["memory"].get("entrada") or "")
                m_tokens = set(self.codificador.vocab.tokenizar(_sin_tildes(mem_text)))
                overlap = len(q_tokens & m_tokens) / max(1, len(q_tokens | m_tokens))
                item["score"] = 0.65 * item["score"] + 0.35 * overlap
            recuerdos.sort(key=lambda x: x["score"], reverse=True)
        mejor_recuerdo = recuerdos[0] if recuerdos else None

        return {
            "vector": vector,
            "task": ruta["task"],
            "confidence": ruta["confidence"],
            "probabilities": ruta["probabilities"],
            "memories": recuerdos,
            "best_memory": mejor_recuerdo
        }

    def aprender(self, entrada, salida, tarea=None, importancia=1.0, confianza=1.0, lr=None):

        with self._lock:

            vector_in = self.codificador.codificar(entrada)
            vector_target = self.codificador.codificar(salida)

            pensamiento = self.pensar(entrada)

            if tarea is None:
                tarea = pensamiento["task"]

            lr_final = lr or self.cfg["learning_rate"]

            self.router.train(vector_in, tarea, lr_final)

            loss = self.brain.train_batch(
                vector_in[None, :], vector_target[None, :], lr_final, self.cfg["gradient_clip"]
            )

            self.memoria_episodica.agregar(
                vector_in, vector_target,
                entrada=entrada, respuesta=salida, tarea=tarea,
                importancia=importancia, confianza=confianza
            )

            self.loss_history.append(loss)
            self.global_step += 1

            return {"loss": loss, "task": tarea, "confidence": pensamiento["confidence"], "step": self.global_step}

    def aprender_batch(self, ejemplos, lr=None):

        with self._lock:

            X = np.asarray([self.codificador.codificar(e) for e, _ in ejemplos])
            Y = np.asarray([self.codificador.codificar(s) for _, s in ejemplos])

            loss = self.brain.train_batch(X, Y, lr or self.cfg["learning_rate"], self.cfg["gradient_clip"])

            self.global_step += 1
            self.loss_history.append(loss)

            return loss

    # --------------------------------------------------------
    # CONVERSACIÓN
    # --------------------------------------------------------

    # Palabras que sugieren que la respuesta necesita datos frescos
    # que Ajolote no puede tener en su memoria (por definición, algo
    # "de hoy" o "actual" no pudo haberse aprendido antes).
    _PISTAS_WEB = (
        "internet", "en la web", "busca en la web", "búscalo",
        "noticias", "última hora", "hoy", "ahora mismo", "actual",
        "actualmente", "precio de", "cotización", "clima en",
        "según internet", "qué está pasando", "qué pasó con",
    )

    def _necesita_datos_web(self, texto: str) -> bool:
        if not self.cfg.get("web", {}).get("enabled", True):
            return False
        texto_low = texto.lower()
        return any(pista in texto_low for pista in self._PISTAS_WEB)

    def _contexto_web(self, texto: str):
        """Busca en la web (con caché) y arma tanto el bloque de
        texto para el prompt como la lista de fuentes para citar en
        la respuesta final. Nunca lanza excepción: si la búsqueda
        falla o no hay red, devuelve vacío y la conversación sigue
        con lo que ya tenía (memoria/modelo), sin cortarse."""

        try:
            resultados = self.web.buscar_duckduckgo(texto)
        except Exception as exc:
            logger.debug("Búsqueda web falló: %s", exc)
            return "", []

        if not resultados:
            return "", []

        lineas = []
        fuentes = []

        for r in resultados:
            lineas.append(f"- {r['titulo']}: {r['snippet']} ({r['url']})")
            fuentes.append(r["url"])

        bloque = "Resultados de una búsqueda web reciente:\n" + "\n".join(lineas)

        return bloque, fuentes

    def _construir_mensajes(self, texto, tarea, confianza, pensamiento, contexto_web=""):
        """Arma la lista de mensajes con rol para /api/chat: system
        (personalidad + memoria relevante + contexto web opcional)
        + historial real de turnos + el mensaje actual."""

        recuerdos_relevantes = []
        for item in pensamiento["memories"][:4]:
            mem = item["memory"]
            if mem.get("entrada") is not None and mem.get("respuesta") is not None:
                recuerdos_relevantes.append(
                    f"- Antes hablaron de: \"{mem.get('entrada')}\" -> \"{mem.get('respuesta')}\""
                )

        contexto_memoria = (
            "\n".join(recuerdos_relevantes) if recuerdos_relevantes
            else "(sin recuerdos relevantes para este mensaje)"
        )

        partes_system = [
            self.cfg.get('system_personality', 'Eres Ajolote, un asistente local.'),
            f"Tarea detectada por el router: {tarea} (confianza {confianza:.2f})",
            f"Memoria episódica relevante:\n{contexto_memoria}",
        ]

        if contexto_web:
            partes_system.append(
                contexto_web + "\n\nUsa estos resultados solo si son relevantes. "
                "Si los usas, menciona de forma natural que la información viene "
                "de una búsqueda reciente."
            )

        system_prompt = "\n\n".join(partes_system)

        mensajes = [{"role": "system", "content": system_prompt}]
        mensajes.extend(self.conversacion.mensajes())
        mensajes.append({"role": "user", "content": texto})

        return mensajes

    def conversar(self, texto):
        return self._conversar_impl(texto)

    def conversar_stream(self, texto) -> Iterator[str]:
        """Streaming real: no espera a que Ollama termine para imprimir."""
        math_result = self._matematica_rapida(texto)
        if math_result is not None:
            self._registrar_respuesta(texto, math_result["respuesta_txt"], "matematica", 1.2)
            yield math_result["respuesta_txt"]
            return

        if not isinstance(texto, str):
            result = self._conversar_impl(texto, ya_transmitido=True)
            if isinstance(result.get("respuesta"), str):
                yield result["respuesta"]
            return

        key = _sin_tildes(texto.lower()).strip()
        cached = self.respuesta_cache.get(key)
        if cached is not None:
            self._registrar_respuesta(texto, cached, "memoria", 1.0)
            yield cached
            return

        if self.memoria_conversacional.parece_correccion(texto) and self.conversacion.turnos:
            prev = next((x["content"] for x in reversed(self.conversacion.turnos) if x["role"] == "assistant"), None)
            if prev:
                self.memoria_conversacional.aprender_correccion(prev, texto)

        self.memoria_trabajo.agregar(f"Usuario: {texto}")
        pensamiento = self.pensar(texto)
        tarea = pensamiento["task"]
        confianza = pensamiento["confidence"]
        recuerdo = pensamiento.get("best_memory")
        if (tarea == "memoria" or (recuerdo and recuerdo["score"] > 0.78)) and recuerdo:
            respuesta = recuerdo["memory"].get("respuesta")
            if isinstance(respuesta, str):
                self.respuesta_cache.set(key, respuesta)
                self._registrar_respuesta(texto, respuesta, "memoria", 1.2)
                yield respuesta
                return

        contexto_web, fuentes_web = (self._contexto_web(texto) if self._necesita_datos_web(texto) else ("", []))
        mensajes = self._construir_mensajes(texto, tarea, confianza, pensamiento, contexto_web)
        piezas = []
        for fragmento in self.generador.generar_stream(mensajes):
            piezas.append(fragmento)
            yield fragmento

        respuesta_local = "".join(piezas).strip()
        if respuesta_local:
            if fuentes_web:
                respuesta_local += "\n\nFuentes: " + ", ".join(fuentes_web[:3])
            self.respuesta_cache.set(key, respuesta_local)
            self._registrar_respuesta(texto, respuesta_local, tarea, max(0.70, confianza))
        else:
            fallback = (
                "No tengo el modelo de lenguaje local disponible ahora mismo (¿está Ollama corriendo?), "
                "así que no puedo conversar libremente. Sí puedo ayudarte con cálculos y memoria."
            )
            self._registrar_respuesta(texto, fallback, tarea, confianza)
            yield fallback

    def _registrar_respuesta(self, texto, respuesta, tarea="general", importancia=0.8):
        self.memoria_trabajo.agregar(f"Ajolote: {respuesta}")
        if isinstance(texto, str) and isinstance(respuesta, str):
            self.conversacion.agregar_usuario(texto)
            self.conversacion.agregar_asistente(respuesta)
            self.memoria_conversacional.registrar_turno(texto, respuesta, tarea, importancia)

    def _matematica_rapida(self, texto):
        if not isinstance(texto, str):
            return None
        expr = self._extraer_expresion_matematica(texto)
        if expr is None:
            normal = _sin_tildes(texto.lower())
            if not any(p in normal for p in ("simplifica", "factoriza", "deriva", "integra", "ecuacion")) and "=" not in texto:
                return None
            expr = texto.strip()
        key = _sin_tildes(expr.lower()).replace(" ", "")
        cached = self.math_cache.get(key)
        if cached is not None:
            return cached
        try:
            op = MotorAlgebraico.operar(expr)
            r = op["resultado"]
            respuesta = self._formatear_matematica(r)
            result = {"respuesta": r, "respuesta_txt": respuesta, "task": "matematica", "confidence": 0.9999, "source": "motor_algebraico"}
            self.math_cache.set(key, result)
            return result
        except Exception as exc:
            logger.debug("Motor algebraico rechazó '%s': %s", texto, exc)
            return None

    @staticmethod
    def _formatear_matematica(resultado):
        try:
            if sp is not None:
                if getattr(resultado, "is_Integer", False):
                    return str(int(resultado))
                if getattr(resultado, "is_Rational", False):
                    return str(resultado)
                if getattr(resultado, "is_Float", False):
                    valor = float(resultado)
                    return str(int(valor)) if valor.is_integer() else str(valor)
        except Exception:
            pass
        return str(resultado)

    def _conversar_impl(self, texto, ya_transmitido: bool = False):

        # V6: matemáticas antes que router/LLM.
        math_result = self._matematica_rapida(texto)
        if math_result is not None:
            respuesta_txt = math_result["respuesta_txt"]
            self.memoria_trabajo.agregar(f"Usuario: {texto}")
            self.memoria_trabajo.agregar(f"Ajolote: {respuesta_txt}")
            if isinstance(texto, str):
                self.conversacion.agregar_usuario(texto)
                self.conversacion.agregar_asistente(respuesta_txt)
                self.memoria_conversacional.registrar_turno(texto, respuesta_txt, "matematica", 1.2)
            return math_result

        if isinstance(texto, str):
            self.memoria_trabajo.agregar(f"Usuario: {texto}")
            if self.memoria_conversacional.parece_correccion(texto) and self.conversacion.turnos:
                prev = next((x["content"] for x in reversed(self.conversacion.turnos) if x["role"] == "assistant"), None)
                if prev:
                    self.memoria_conversacional.aprender_correccion(prev, texto)

        pensamiento = self.pensar(texto)
        tarea = pensamiento["task"]
        confianza = pensamiento["confidence"]

        # ----------------------------------------------------
        # ELECTRÓNICA (determinista)
        # ----------------------------------------------------
        if tarea == "electronica" and isinstance(texto, dict):

            resultado = self.motor.diagnosticar(
                texto.get("V"), texto.get("R"), texto.get("I"), texto.get("P")
            )

            return {
                "respuesta": resultado, "task": tarea,
                "confidence": resultado["confianza"], "source": "motor_simbolico"
            }

        # ----------------------------------------------------
        # MEMORIA (recuerdo casi exacto)
        # ----------------------------------------------------
        if tarea == "memoria" or (
            pensamiento["best_memory"] is not None
            and pensamiento["best_memory"]["score"] > 0.6
        ):

            recuerdo = pensamiento["best_memory"]

            if recuerdo and recuerdo["score"] > 0.6:

                memory = recuerdo["memory"]
                respuesta_txt = memory.get("respuesta")

                if isinstance(respuesta_txt, str):
                    self.memoria_trabajo.agregar(f"Ajolote: {respuesta_txt}")
                    if isinstance(texto, str):
                        self.conversacion.agregar_usuario(texto)
                        self.conversacion.agregar_asistente(respuesta_txt)

                return {
                    "respuesta": respuesta_txt, "task": tarea,
                    "confidence": min(0.99, recuerdo["score"]), "source": "memoria"
                }

        # ----------------------------------------------------
        # GENERACIÓN CONVERSACIONAL LOCAL
        # ----------------------------------------------------
        if isinstance(texto, str):

            # NUEVO EN V5.2: si el mensaje parece necesitar datos
            # frescos ("hoy", "noticias", "precio de", etc.), se
            # busca en la web ANTES de generar, y el resultado se
            # inyecta como contexto (RAG simple) en vez de dejar que
            # el modelo local invente algo desactualizado.
            contexto_web, fuentes_web = (
                self._contexto_web(texto) if self._necesita_datos_web(texto) else ("", [])
            )

            mensajes = self._construir_mensajes(texto, tarea, confianza, pensamiento, contexto_web)

            piezas = list(self.generador.generar_stream(mensajes))
            respuesta_local = "".join(piezas).strip() if piezas else None

            if respuesta_local:

                if fuentes_web:
                    fuentes_texto = "\n\nFuentes: " + ", ".join(fuentes_web[:3])
                    respuesta_local = respuesta_local + fuentes_texto

                vector_respuesta = self.codificador.codificar(respuesta_local)

                # BUG FIX V5.1: en V5.0 esta llamada faltaba el
                # argumento obligatorio `salida` y tronaba con
                # TypeError en cada respuesta generada.
                self.memoria_episodica.agregar(
                    pensamiento["vector"],
                    vector_respuesta,
                    entrada=texto,
                    respuesta=respuesta_local,
                    tarea=tarea,
                    importancia=0.8,
                    confianza=max(0.70, confianza),
                )

                self.memoria_trabajo.agregar(f"Ajolote: {respuesta_local}")
                self.conversacion.agregar_usuario(texto)
                self.conversacion.agregar_asistente(respuesta_local)
                # Registro explícito para el aprendizaje conversacional V6.
                # Se conserva la memoria episódica existente y se aumenta
                # la importancia de turnos cuando el usuario corrige.
                if self.memoria_conversacional.parece_correccion(texto):
                    self.memoria_conversacional.registrar_turno(texto, respuesta_local, tarea, 2.0)

                return {
                    "respuesta": respuesta_local, "task": tarea,
                    "confidence": max(0.70, confianza),
                    "source": "generador_local_stream" if ya_transmitido else "generador_local",
                }

            # ------------------------------------------------
            # DEGRADACIÓN EXPLÍCITA (sin modelo local disponible)
            # ------------------------------------------------
            # BUG FIX V5.1: V5.0 caía aquí en un fallback que podía
            # devolver un np.ndarray crudo como "respuesta" en modo
            # texto. Ahora siempre se responde con texto legible.
            #
            # NUEVO EN V5.2: si ya se hizo una búsqueda web (se pagó
            # el costo de red) pero el modelo local no está para
            # redactar la respuesta, se entregan los resultados
            # crudos en vez de tirarlos — mejor un dato sin pulir
            # que nada.
            if contexto_web:
                respuesta_txt = (
                    "No tengo el modelo de lenguaje local para redactar esto, "
                    "pero esto es lo que encontré en una búsqueda:\n\n" + contexto_web
                )
            elif not self.generador.disponible():
                respuesta_txt = (
                    "No tengo el modelo de lenguaje local disponible ahora mismo "
                    "(¿está Ollama corriendo?), así que no puedo conversar libremente. "
                    "Sí puedo ayudarte con cálculos, electrónica o lo que tenga en memoria."
                )
            else:
                respuesta_txt = (
                    "El modelo de lenguaje local no devolvió una respuesta esta vez. "
                    "¿Puedes reformular el mensaje?"
                )

            self.memoria_trabajo.agregar(f"Ajolote: {respuesta_txt}")

            return {
                "respuesta": respuesta_txt, "task": tarea,
                "confidence": confianza, "source": "fallback_texto"
            }

        # ----------------------------------------------------
        # ENTRADA NO TEXTUAL SIN RUTA ESPECÍFICA
        # ----------------------------------------------------
        return {
            "respuesta": "No tengo una forma determinista de responder a esta entrada.",
            "task": tarea, "confidence": confianza, "source": "fallback_no_texto"
        }

    def recordar(self, pista, top_k=5):
        vector = self.codificador.codificar(pista)
        return self.memoria_episodica.buscar(vector, top_k)

    def aprender_concepto(self, concepto, datos=None):
        self.memoria_semantica.agregar_concepto(concepto, datos)

    def relacionar(self, sujeto, relacion, objeto):
        self.memoria_semantica.relacionar(sujeto, relacion, objeto)

    def consolidar_memoria(self):

        with self._lock:
            umbral = self.cfg.get("consolidation_similarity", 0.97)
            fusionados = self.memoria_episodica.consolidar_memoria(umbral)
            logger.info("Consolidación: %d recuerdos fusionados/eliminados", fusionados)
            return fusionados

    def estado(self):

        ultima_loss = self.loss_history[-1] if self.loss_history else None

        return {
            "version": self.VERSION,
            "step": self.global_step,
            "memorias": len(self.memoria_episodica.memories),
            "conceptos": len(self.memoria_semantica.nodes),
            "relaciones": len(self.memoria_semantica.relations),
            "plugins": list(self.herramientas.tools.keys()),
            "ultima_loss": ultima_loss,
            # MEJORA V5.1: estado real cacheado, no solo lo que dice
            # config.json (que solo indica si está habilitado, no si
            # el servidor efectivamente responde).
            "ollama_disponible": self.generador.disponible(),
            "turnos_en_contexto": len(self.conversacion.turnos),
            "cache_matematica": len(self.math_cache.data),
            "cache_respuestas": len(self.respuesta_cache.data),
            "motor_algebraico": sp is not None,
        }

    def guardar(self, carpeta="ajolote_core"):

        root = Path(carpeta)
        brain_dir = root / "brain"
        memory_dir = root / "memory"
        plugin_dir = root / "plugins"

        for d in (brain_dir, memory_dir, plugin_dir):
            d.mkdir(parents=True, exist_ok=True)

        model_data = {f"layer_{i}": layer.save() for i, layer in enumerate(self.brain.layers)}
        _guardar_json_atomico(brain_dir / "model.json", model_data)
        _guardar_json_atomico(brain_dir / "router.json", self.router.save())

        self.memoria_episodica.save(memory_dir / "episodic.json")
        self.memoria_semantica.save(memory_dir / "semantic.json")

        vocab = {w: v.tolist() for w, v in self.codificador.vocab.embeddings.items()}
        _guardar_json_atomico(memory_dir / "vocab.json", vocab)

        estado = self.estado()
        estado["loss_history"] = self.loss_history[-1000:]
        estado["working_memory"] = self.memoria_trabajo.items
        # MEJORA V5.1: el historial de conversación también se
        # persiste, para que /salir + reabrir no pierda el hilo.
        estado["conversacion"] = self.conversacion.mensajes()

        _guardar_json_atomico(root / "state.json", estado, indent=2, ensure_ascii=False)

        _guardar_json_atomico(plugin_dir / "registry.json", self.herramientas.listar(), indent=2, ensure_ascii=False)

        logger.info("AJOLOTE V%s guardado en %s", self.VERSION, carpeta)

    def cargar(self, carpeta="ajolote_core"):

        root = Path(carpeta)
        brain_dir = root / "brain"
        memory_dir = root / "memory"

        model_path = brain_dir / "model.json"
        if model_path.exists():
            with open(model_path, "r", encoding="utf-8") as f:
                model_data = json.load(f)
            for i, layer in enumerate(self.brain.layers):
                layer.load(model_data[f"layer_{i}"])

        router_path = brain_dir / "router.json"
        if router_path.exists():
            with open(router_path, "r", encoding="utf-8") as f:
                self.router.load(json.load(f))

        self.memoria_episodica.load(memory_dir / "episodic.json")
        self.memoria_semantica.load(memory_dir / "semantic.json")

        vocab_path = memory_dir / "vocab.json"
        if vocab_path.exists():
            with open(vocab_path, "r", encoding="utf-8") as f:
                vocab = json.load(f)
            self.codificador.vocab.embeddings = {w: np.array(v) for w, v in vocab.items()}

        state_path = root / "state.json"
        if state_path.exists():
            with open(state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
            self.global_step = state.get("step", 0)
            self.loss_history = state.get("loss_history", [])
            self.memoria_trabajo.items = state.get("working_memory", [])
            self.conversacion.turnos = state.get("conversacion", [])

        logger.info("AJOLOTE V%s restaurado desde %s", self.VERSION, carpeta)

    def checkpoint(self):
        path = f"checkpoints/step_{self.global_step}"
        self.guardar(path)
        return path


# ============================================================
# CHAT INTERACTIVO
# ============================================================

def chat_terminal(cerebro: AjoloteCore):

    nombre = cerebro.cfg.get("assistant_name", "Ajolote")

    print(f"\n{nombre} Core V{cerebro.VERSION}")
    print("Escribe /ayuda para ver comandos. /salir para terminar.\n")

    while True:

        try:
            entrada = input("Tú > ").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{nombre} > Hasta luego.")
            break

        if not entrada:
            continue

        cmd = entrada.lower()

        if cmd == "/salir":
            cerebro.guardar()
            print(f"{nombre} > Estado guardado. Hasta luego.")
            break

        if cmd == "/ayuda":
            print(f"""
Comandos:
  /ayuda        muestra esta ayuda
  /estado       estado del cerebro
  /rendimiento  métricas rápidas de rendimiento y cachés
  /memoria      últimos recuerdos guardados
  /historial    turnos de la conversación actual
  /conceptos    conceptos semánticos
  /guardar      guarda el modelo y memorias
  /checkpoint   crea un checkpoint
  /consolidar   fusiona recuerdos similares
  /ollama       comprueba el generador local (chequeo real, no cacheado)
  /web <texto>  busca en la web directamente (sin pasar por el LLM)
  /feed <url>   lee un RSS/Atom directamente
  /aprender <texto> | <respuesta>   guarda una asociación explícita
  /limpiar      limpia memoria de trabajo y el historial de conversación
  /salir        guarda y termina
""")
            continue

        if cmd == "/estado":
            print(json.dumps(cerebro.estado(), indent=2, ensure_ascii=False))
            continue

        if cmd == "/rendimiento":
            print(json.dumps({"version": cerebro.VERSION, "cache_matematica": len(cerebro.math_cache.data), "cache_respuestas": len(cerebro.respuesta_cache.data), "memorias": len(cerebro.memoria_episodica.memories), "ollama_cacheado": cerebro.generador._ultimo_estado}, indent=2, ensure_ascii=False))
            continue

        if cmd == "/memoria":
            for m in cerebro.memoria_episodica.memories[-10:]:
                print("-", m.get("entrada"), "=>", m.get("respuesta"))
            continue

        if cmd == "/historial":
            for turno in cerebro.conversacion.mensajes():
                print(f"[{turno['role']}] {turno['content']}")
            continue

        if cmd == "/conceptos":
            for concepto_nombre, data in cerebro.memoria_semantica.nodes.items():
                print("-", concepto_nombre, ":", data.get("datos"))
            continue

        if cmd == "/guardar":
            cerebro.guardar()
            print(f"{nombre} > Guardado.")
            continue

        if cmd == "/checkpoint":
            ruta = cerebro.checkpoint()
            print(f"{nombre} > Checkpoint creado en {ruta}")
            continue

        if cmd == "/consolidar":
            print(f"{nombre} > Recuerdos fusionados:", cerebro.consolidar_memoria())
            continue

        if cmd == "/ollama":
            disponible = cerebro.generador.disponible(forzar=True)
            print(f"{nombre} > Ollama:", "disponible" if disponible else "no disponible")
            continue

        if cmd.startswith("/aprender "):
            dato = entrada[len("/aprender "):].strip()
            if "|" not in dato:
                print(f"{nombre} > Usa: /aprender pregunta | respuesta")
            else:
                pregunta, respuesta = [x.strip() for x in dato.split("|", 1)]
                cerebro.memoria_conversacional.registrar_turno(pregunta, respuesta, "memoria", 2.0)
                cerebro.guardar()
                print(f"{nombre} > Aprendido y guardado.")
            continue

        if cmd == "/limpiar":
            cerebro.memoria_trabajo.items = []
            cerebro.conversacion.limpiar()
            print(f"{nombre} > Memoria de trabajo e historial limpiados.")
            continue

        if cmd.startswith("/web "):
            consulta = entrada[len("/web "):].strip()
            inicio = time.time()
            resultados = cerebro.web.buscar_duckduckgo(consulta)
            duracion = time.time() - inicio
            print(f"{nombre} > {len(resultados)} resultados en {duracion:.2f}s:")
            for r in resultados:
                print(f"  - {r['titulo']} ({r['url']})")
                print(f"    {r['snippet']}")
            continue

        if cmd.startswith("/feed "):
            url_feed = entrada[len("/feed "):].strip()
            inicio = time.time()
            items = cerebro.web.leer_feed(url_feed)
            duracion = time.time() - inicio
            print(f"{nombre} > {len(items)} entradas en {duracion:.2f}s:")
            for it in items:
                print(f"  - [{it['fecha']}] {it['titulo']} ({it['url']})")
            continue

        # Streaming real: se imprime cada fragmento apenas llega.
        print(f"{nombre} > ", end="", flush=True)

        recibido_algo = False
        for fragmento in cerebro.conversar_stream(entrada):
            print(fragmento, end="", flush=True)
            recibido_algo = True

        if not recibido_algo:
            print("(sin respuesta)")

        print()


# ============================================================
# PRUEBA / ARRANQUE
# ============================================================

if __name__ == "__main__":

    cerebro = AjoloteCore()

    if not cerebro.memoria_episodica.memories:

        frases = [
            ("hola", "Hola, soy Ajolote Core. Estoy listo para ayudarte.", "lenguaje"),
            ("quien eres", "Soy Ajolote Core, un sistema local con memoria, herramientas y aprendizaje experimental.", "lenguaje"),
            ("qué puedes hacer", "Puedo conversar, recordar experiencias, aprender asociaciones y usar herramientas.", "lenguaje"),
        ]

        for entrada, salida, tarea in frases:
            cerebro.aprender(entrada, salida, tarea=tarea, importancia=1.2)

        cerebro.aprender_concepto("Ajolote Core", {"tipo": "IA local híbrida", "version": cerebro.VERSION})
        cerebro.aprender_concepto("Ley de Ohm", {"formula": "V = I * R", "categoria": "electricidad"})
        cerebro.relacionar("Ley de Ohm", "pertenece_a", "electricidad")
        cerebro.relacionar("Ajolote Core", "tiene", "memoria episódica")

        cerebro.guardar()

    chat_terminal(cerebro)

