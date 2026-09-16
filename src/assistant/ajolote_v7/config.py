from __future__ import annotations

import copy
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger("ajolote")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("[%(levelname)s] %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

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
        "model": "qwen2.5:3b",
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

