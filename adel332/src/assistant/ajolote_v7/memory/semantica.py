from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List
from ..utils import _guardar_json_atomico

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

