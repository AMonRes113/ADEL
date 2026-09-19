from __future__ import annotations
import time

class MemoriaTrabajo:

    def __init__(self, max_items=8):
        self.max_items = max_items
        self.items: List[Dict[str, Any]] = []

    def agregar(self, texto):
        self.items.append({"texto": texto, "timestamp": time.time()})
        self.items = self.items[-self.max_items:]

    def contexto(self):
        return "\n".join(item["texto"] for item in self.items)

