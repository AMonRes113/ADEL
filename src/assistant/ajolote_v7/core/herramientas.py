from __future__ import annotations
from typing import Any, Callable, Dict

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

