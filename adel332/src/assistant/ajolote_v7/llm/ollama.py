from __future__ import annotations

import json
import time
from typing import Iterator
from ..config import logger
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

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


    def modelos(self) -> list[str]:
        """Devuelve los modelos instalados en la instancia local de Ollama."""
        try:
            req = urllib.request.Request(self._base_url() + "/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=self.cfg.get("ollama", {}).get("ping_timeout", 2)) as response:
                data = json.loads(response.read().decode("utf-8"))
            return [str(m.get("name")) for m in data.get("models", []) if m.get("name")]
        except Exception:
            return []

    def seleccionar_modelo_disponible(self) -> str | None:
        """Elige automáticamente un modelo instalado, sin introducir otro proveedor."""
        modelos = self.modelos()
        if not modelos:
            self._ultimo_estado = False
            return None
        configurado = self.cfg.get("ollama", {}).get("model", "")
        preferidos = [configurado, "qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b", "llama3.2:3b"]
        elegido = modelos[0]
        for preferido in preferidos:
            if not preferido:
                continue
            match = next((m for m in modelos if m == preferido or m.startswith(preferido + ":")), None)
            if match:
                elegido = match
                break
        self.cfg.setdefault("ollama", {})["model"] = elegido
        self._ultimo_estado = True
        self._ultimo_chequeo = time.time()
        return elegido

    def estado(self) -> dict:
        modelos = self.modelos()
        configurado = self.cfg.get("ollama", {}).get("model", "")
        activo = configurado in modelos
        if not activo and modelos:
            elegido = self.seleccionar_modelo_disponible()
            configurado = elegido or configurado
            activo = bool(elegido)
        return {
            "provider": "ollama",
            "available": bool(modelos),
            "model": configurado,
            "models": modelos,
            "model_ready": activo,
            "base_url": self._base_url(),
        }

    def _payload(self, mensajes: List[Dict[str, str]], stream: bool) -> Dict[str, Any]:

        ollama_cfg = self.cfg.get("ollama", {})

        return {
            "model": ollama_cfg.get("model", "qwen2.5:3b"),
            "messages": mensajes,
            "stream": stream,
            "options": {
                "temperature": ollama_cfg.get("temperature", 0.7),
                "num_predict": ollama_cfg.get("num_predict", 220),
                "num_ctx": ollama_cfg.get("num_ctx", 4096),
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

