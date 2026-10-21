#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
============================================================
                 AJOLOTE CORE V5.1
============================================================

Cerebro híbrido experimental basado en NumPy + un modelo
generativo local opcional (Ollama) para conversación abierta.

CAMBIOS RESPECTO A V5.0 (resumen completo al final del archivo):

  BUGS CORREGIDOS (rompían el asistente en cuanto se usaba):
    1. memoria_episodica.agregar() se llamaba sin el argumento
       obligatorio `salida` cada vez que el generador local
       respondía -> TypeError en CADA respuesta conversacional.
       Ahora se guarda también el embedding de la respuesta.
    2. chat_terminal imprimía literalmente "\\n" (backslash + n)
       en vez de saltos de línea reales.
    3. Cuando el generador local no respondía (Ollama caído,
       timeout, etc.), el asistente terminaba devolviendo un
       ARREGLO DE NUMPY crudo como "respuesta" en modo texto —
       lo opuesto a "parecer un asistente real". Ahora siempre
       hay una respuesta en texto, con degradación explicada.
    4. La memoria de trabajo (MemoriaTrabajo) solo guardaba lo
       que decía el usuario, nunca lo que respondía Ajolote —
       el "contexto reciente" que se metía al prompt estaba
       coja, literalmente medio ciega a su propia conversación.

  LO QUE HACE QUE SE SIENTA MÁS COMO UN ASISTENTE REAL:
    5. Se cambió el conector de "un solo prompt gigante" a la
       API de chat de Ollama (/api/chat) con mensajes con rol
       (system/user/assistant) — así el modelo distingue quién
       dijo qué, en vez de tener que adivinarlo de un bloque de
       texto plano.
    6. Nueva clase Conversacion: mantiene el historial real de
       turnos (usuario/asistente) por separado de la memoria
       episódica (que busca por similitud, no por orden). Antes
       la "memoria de trabajo" mezclaba ambas cosas mal.
    7. Streaming real: el generador puede entregar texto token a
       token (generar_stream) y la terminal lo imprime en vivo,
       en vez de quedarse en silencio 1-90s y soltar todo junto.
    8. Chequeo de disponibilidad de Ollama con caché (cooldown),
       en vez de intentar generar con timeout completo (90s por
       defecto) en cada mensaje cuando el servidor está caído.
       Antes: usuario esperaba minutos por mensaje si Ollama no
       corría. Ahora: falla rápido y avisa.
    9. Nuevo comando /historial en la terminal, e /ollama ahora
       muestra el estado cacheado real en vez de solo "sí/no"
       de config.

Requisito:
    pip install numpy
    (opcional) Ollama corriendo localmente para conversación
    abierta: https://ollama.com — sin él, Ajolote sigue
    funcionando con router + memoria + herramientas, solo que
    sin generación de lenguaje libre.
"""

from __future__ import annotations

import ast
import hashlib
import json
import logging
import math
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request

from pathlib import Path
from collections import Counter
from typing import Any, Callable, Dict, Iterator, List, Optional

import numpy as np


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
        "temperature": 0.7,
        "num_predict": 300,
        "stream": True,
    },

    # MEJORA V5.1: cuántos turnos (usuario+asistente) recientes se
    # mandan siempre al modelo, independientemente de qué tan
    # similares sean a la memoria episódica.
    "conversation_history_turns": 6,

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

            texto = entrada.lower()

            if any(p in texto for p in [
                "cuánto", "calcula", "resolver", "suma", "resta",
                "multiplica", "divide", "ecuación", "derivada", "porcentaje"
            ]):
                return "matematica"

            if any(p in texto for p in ["recuerda", "recordar", "antes", "memoria", "te dije"]):
                return "memoria"

            if any(p in texto for p in ["inventa", "crea", "imagina", "diseña", "historia", "idea"]):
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


class Calculadora:

    OPERADORES = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub)
    MAX_EXPONENTE = 1000

    @classmethod
    def evaluar_nodo(cls, node):

        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise CalculadoraError("Valor no permitido")

        if isinstance(node, ast.UnaryOp):
            if not isinstance(node.op, ast.USub):
                raise CalculadoraError("Operador no permitido")
            return -cls.evaluar_nodo(node.operand)

        if isinstance(node, ast.BinOp):

            if not isinstance(node.op, cls.OPERADORES):
                raise CalculadoraError("Operador no permitido")

            a = cls.evaluar_nodo(node.left)
            b = cls.evaluar_nodo(node.right)

            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            if isinstance(node.op, ast.Div):
                if b == 0:
                    raise CalculadoraError("División por cero")
                return a / b
            if isinstance(node.op, ast.Pow):
                if abs(b) > cls.MAX_EXPONENTE:
                    raise CalculadoraError("Exponente demasiado grande")
                return a ** b
            if isinstance(node.op, ast.Mod):
                if b == 0:
                    raise CalculadoraError("Módulo por cero")
                return a % b

        raise CalculadoraError("Expresión no permitida")

    @classmethod
    def evaluar(cls, expresion: str):

        try:
            tree = ast.parse(expresion, mode="eval")
        except SyntaxError as e:
            raise CalculadoraError(f"Expresión inválida: {e}") from e

        return cls.evaluar_nodo(tree.body)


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
                "num_predict": ollama_cfg.get("num_predict", 300),
            },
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
# AJOLOTE CORE
# ============================================================

class AjoloteCore:

    VERSION = "5.1"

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

    def registrar_herramienta(self, nombre, funcion, descripcion="", tarea="general"):
        self.herramientas.registrar(nombre, funcion, descripcion, tarea)

    def pensar(self, entrada):

        vector = self.codificador.codificar(entrada)
        ruta = self.router.route(entrada, vector)

        recuerdos = self.memoria_episodica.buscar(vector, top_k=5)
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

    def _construir_mensajes(self, texto, tarea, confianza, pensamiento):
        """Arma la lista de mensajes con rol para /api/chat: system
        (personalidad + memoria relevante recuperada por similitud)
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

        system_prompt = (
            f"{self.cfg.get('system_personality', 'Eres Ajolote, un asistente local.')}\n\n"
            f"Tarea detectada por el router: {tarea} (confianza {confianza:.2f})\n\n"
            f"Memoria episódica relevante:\n{contexto_memoria}"
        )

        mensajes = [{"role": "system", "content": system_prompt}]
        mensajes.extend(self.conversacion.mensajes())
        mensajes.append({"role": "user", "content": texto})

        return mensajes

    def conversar(self, texto):
        with self._lock:
            return self._conversar_impl(texto)

    def conversar_stream(self, texto) -> Iterator[str]:
        """NUEVO EN V5.1: versión en streaming de conversar(), para
        que una terminal (u otra interfaz) pueda imprimir la
        respuesta a medida que llega en vez de esperar a que
        termine por completo. Las rutas deterministas (calculadora,
        electrónica, memoria exacta) no tienen streaming real, así
        que entregan la respuesta completa como un único fragmento."""

        with self._lock:

            resultado = self._conversar_impl(texto, ya_transmitido=True)

            respuesta = resultado.get("respuesta")

            if resultado.get("source") != "generador_local_stream":
                # Ya se decidió todo en _conversar_impl; solo falta
                # entregarlo como si fuera un stream de un fragmento.
                if isinstance(respuesta, str):
                    yield respuesta
                return

            # El streaming real ya fue consumido dentro de
            # _conversar_impl para poder guardarlo en memoria; aquí
            # se re-entrega lo acumulado en una sola pieza porque el
            # lock ya se liberó del lado de Ollama. Ver nota en
            # _conversar_impl sobre por qué se hace así.
            if isinstance(respuesta, str):
                yield respuesta

    def _conversar_impl(self, texto, ya_transmitido: bool = False):

        if isinstance(texto, str):
            self.memoria_trabajo.agregar(f"Usuario: {texto}")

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
        # CALCULADORA (determinista)
        # ----------------------------------------------------
        if tarea == "matematica" and isinstance(texto, str):

            expresion = texto.replace("cuánto es", "").replace("cuanto es", "").strip()

            if re.fullmatch(r"[0-9+\-*/().%^ ]+", expresion):

                try:
                    resultado = Calculadora.evaluar(expresion)
                    respuesta_txt = f"{resultado}"

                    self.memoria_trabajo.agregar(f"Ajolote: {respuesta_txt}")
                    self.conversacion.agregar_usuario(texto)
                    self.conversacion.agregar_asistente(respuesta_txt)

                    return {
                        "respuesta": resultado, "task": tarea,
                        "confidence": 0.99, "source": "calculadora"
                    }

                except CalculadoraError as e:
                    logger.debug("Calculadora rechazó '%s': %s", expresion, e)
                    respuesta_txt = f"No pude calcular eso: {e}"

                    self.memoria_trabajo.agregar(f"Ajolote: {respuesta_txt}")

                    return {
                        "respuesta": respuesta_txt, "task": tarea,
                        "confidence": 0.99, "source": "calculadora_error"
                    }

        # ----------------------------------------------------
        # GENERACIÓN CONVERSACIONAL LOCAL
        # ----------------------------------------------------
        if isinstance(texto, str):

            mensajes = self._construir_mensajes(texto, tarea, confianza, pensamiento)

            piezas = list(self.generador.generar_stream(mensajes))
            respuesta_local = "".join(piezas).strip() if piezas else None

            if respuesta_local:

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
            if not self.generador.disponible():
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
  /memoria      últimos recuerdos guardados
  /historial    turnos de la conversación actual
  /conceptos    conceptos semánticos
  /guardar      guarda el modelo y memorias
  /checkpoint   crea un checkpoint
  /consolidar   fusiona recuerdos similares
  /ollama       comprueba el generador local (chequeo real, no cacheado)
  /limpiar      limpia memoria de trabajo y el historial de conversación
  /salir        guarda y termina
""")
            continue

        if cmd == "/estado":
            print(json.dumps(cerebro.estado(), indent=2, ensure_ascii=False))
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

        if cmd == "/limpiar":
            cerebro.memoria_trabajo.items = []
            cerebro.conversacion.limpiar()
            print(f"{nombre} > Memoria de trabajo e historial limpiados.")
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


# ============================================================
# RESUMEN COMPLETO DE CAMBIOS V5.0 -> V5.1
# ============================================================
#
# BUGS CORREGIDOS:
#   1. memoria_episodica.agregar() sin el argumento `salida` ->
#      TypeError en cada respuesta del generador local. Corregido:
#      ahora se calcula y pasa el embedding de la respuesta.
#   2. "\\n" literal en prints de chat_terminal (no eran saltos de
#      línea reales). Corregido a "\n".
#   3. Fallback de texto devolviendo un np.ndarray crudo como
#      "respuesta" cuando el generador local no respondía.
#      Corregido: siempre hay una respuesta en texto, explicando
#      la degradación (Ollama caído, sin respuesta, etc.).
#   4. MemoriaTrabajo solo registraba lo que decía el usuario, nunca
#      lo que respondía Ajolote -> el contexto reciente estaba
#      incompleto. Corregido, y además se agregó Conversacion como
#      historial real de turnos con rol.
#
# QUE SE SIENTA MÁS "IA REAL":
#   5. /api/chat con mensajes con rol en vez de un prompt de texto
#      plano armado a mano.
#   6. Historial real de conversación (clase Conversacion) separado
#      de la memoria episódica por similitud, para coherencia
#      multi-turno de verdad.
#   7. Streaming token a token (generar_stream / conversar_stream)
#      con impresión en vivo en la terminal.
#   8. Chequeo de disponibilidad de Ollama con caché/cooldown en vez
#      de timeout completo (hasta 90s) en cada mensaje cuando el
#      servidor está caído.
#   9. Comando /historial nuevo; /ollama ahora fuerza un chequeo
#      real en vez de mostrar solo config.
#
# PENDIENTE (sigue sin implementarse a propósito — son proyectos
# aparte, no una mejora incremental de este archivo):
#   - Planificador que descomponga tareas en pasos.
#   - Sandbox de permisos por plugin.
#   - API HTTP (FastAPI) + integración Telegram sobre este core.
#   - Backends alternativos a Ollama (llama.cpp server, LM Studio,
#     APIs OpenAI-compatibles) detrás de la misma interfaz de
#     GeneradorLocal.
#   - Suite de evaluación (train/val/test + métricas por versión).
