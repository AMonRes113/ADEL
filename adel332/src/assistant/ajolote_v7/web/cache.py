from __future__ import annotations
import threading
import time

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

