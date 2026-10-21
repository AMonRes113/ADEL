from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Iterator

import numpy as np

from ..config import cargar_config, logger
from ..utils import _guardar_json_atomico, _sin_tildes
from ..encoding.codificador import CodificadorUniversal
from ..brain.brain import Brain
from ..brain.router import Router
from ..memory.episodica import MemoriaEpisodica
from ..memory.semantica import MemoriaSemantica
from ..memory.trabajo import MemoriaTrabajo
from ..memory.conversacion import Conversacion
from ..memory.conversacional import MemoriaConversacionalV6
from ..engines.electrico import MotorSimbolico
from ..engines.algebraico import Calculadora, MotorAlgebraico, sp
from .herramientas import Herramientas
from .cache import CacheLRU
from ..web.conector import ConectorWeb
from ..llm.ollama import GeneradorLocal
from ..knowledge.herramienta import HerramientaConocimiento

class AjoloteCore:


    VERSION = "7.0"

    def __init__(self, config_path="config.json"):

        self.cfg = cargar_config(config_path)
        seed = self.cfg["seed"]

        np.random.seed(seed)

        self.codificador = CodificadorUniversal(
            self.cfg["dim_input"],
            seed
        )

        self.brain = Brain(self.cfg)

        self.router = Router(
            self.cfg["dim_input"],
            self.cfg
        )

        self.memoria_episodica = MemoriaEpisodica(
            self.cfg["max_memories"]
        )

        self.memoria_semantica = MemoriaSemantica()

        self.memoria_trabajo = MemoriaTrabajo(
            self.cfg["working_memory_size"]
        )

        self.conversacion = Conversacion(
            self.cfg.get("conversation_history_turns", 6)
        )

        self.herramientas = Herramientas()
        self.motor = MotorSimbolico()
        self.generador = GeneradorLocal(self.cfg)

        # ==================================================
        # BASE DE CONOCIMIENTO LOCAL
        # ==================================================

        vault_path = (
            Path(__file__).resolve().parents[1]
            / "knowledge"
            / "vault"
        )

        self.conocimiento = HerramientaConocimiento(
            vault_path
        )

        # ==================================================
        # WEB
        # ==================================================

        self.web = ConectorWeb(self.cfg)

        # ==================================================
        # CACHES Y MEMORIA CONVERSACIONAL
        # ==================================================

        self.math_cache = CacheLRU(
            self.cfg.get("math_cache_size", 512)
        )

        self.memoria_conversacional = MemoriaConversacionalV6(
            self
        )

        self.respuesta_cache = CacheLRU(
            self.cfg.get("response_cache_size", 256)
        )

        self.global_step = 0
        self.loss_history = []

        self._lock = threading.Lock()

        self.inicializar_herramientas()

        logger.info(
            "AJOLOTE CORE V%s inicializado",
            self.VERSION
        )

# ========================================================
# HERRAMIENTAS
# ========================================================

    def inicializar_herramientas(self):

        self.herramientas.registrar(
            "calculadora",
            Calculadora.evaluar,
            "Calcula expresiones matemÃ¡ticas",
            "matematica"
        )

        self.herramientas.registrar(
            "ohm",
            self.motor.resolver_electricidad,
            "Resuelve la ley de Ohm",
            "electronica"
        )

        self.herramientas.registrar(
            "diagnostico_electronico",
            self.motor.diagnosticar,
            "Diagnostica un circuito",
            "electronica"
        )

        # ====================================================
        # CONOCIMIENTO LOCAL
        # ====================================================

        self.herramientas.registrar(
            "buscar_conocimiento",
            self.conocimiento.ejecutar,
            "Busca informaciÃ³n en la base de conocimiento local",
            "conocimiento"
        )

        # ====================================================
        # WEB
        # ====================================================

        self.herramientas.registrar(
            "buscar_web",
            self.web.buscar_duckduckgo,
            "Busca en la web (scraping DuckDuckGo, sin API key)",
            "general"
        )

        self.herramientas.registrar(
            "leer_feed",
            self.web.leer_feed,
            "Lee un feed RSS/Atom y devuelve entradas recientes",
            "general"
        )

        self.herramientas.registrar(
            "leer_pagina",
            self.web.fetch_texto,
            "Descarga una URL y extrae su texto legible",
            "general"
        )

    def registrar_herramienta(
        self,
        nombre,
        funcion,
        descripcion="",
        tarea="general"
    ):

        self.herramientas.registrar(
            nombre,
            funcion,
            descripcion,
            tarea
        )

# ========================================================
# DETECCIÃ“N MATEMÃTICA
# ========================================================

    _PATRON_ARITMETICA = re.compile(
        r"^\s*[\d\s().,+\-*/%^]+\s*[?!.]?\s*$"
    )

    _PATRON_CONTENEDOR_MAT = re.compile(
        r"(?:cuanto|cuÃ¡nto|calcula|resolver|resuelve|resultado|cuanto da|cuÃ¡nto da)"
        r".*?([0-9xX_().,+\-*/%^=\s]+)[?!.]?$",
        re.I
    )

    def _extraer_expresion_matematica(self, texto: str):
        if not isinstance(texto, str):
            return None

        t = texto.strip()

        if not t:
            return None

        limpia = re.sub(
            r"[?!.]+$",
            "",
            t
        ).strip()

        if self._PATRON_ARITMETICA.fullmatch(limpia):
            return limpia

        m = self._PATRON_CONTENEDOR_MAT.search(t)

        if m:
            expr = m.group(1).strip()

            if (
                expr
                and re.search(r"\d|[xX]", expr)
                and re.search(r"[+\-*/%^=]", expr)
            ):
                return expr

        if re.search(
            r"\d\s+(?:por|entre)\s+\d",
            t,
            re.I
        ):
            return re.sub(
                r"\bpor\b",
                "*",
                re.sub(
                    r"\bentre\b",
                    "/",
                    t,
                    flags=re.I
                ),
                flags=re.I
            )

        return None

    def _es_aritmetica_pura(self, texto: str) -> bool:
        return (
            self._extraer_expresion_matematica(texto)
            is not None
        )

# ========================================================
# INTENCIÃ“N RÃPIDA
# ========================================================

    def _intencion_rapida(self, texto):
        if not isinstance(texto, str):
            return None

        if self._extraer_expresion_matematica(texto) is not None:
            return "matematica"

        t = _sin_tildes(
            texto.lower()
        ).strip()

        if t in {
            "hola",
            "hey",
            "buenas",
            "buenos dias",
            "buenas tardes",
            "buenas noches"
        }:
            return "lenguaje"

        if any(
            k in t
            for k in (
                "recuerda",
                "recuerdas",
                "que te dije",
                "que sabes de mi",
                "memoria"
            )
        ):
            return "memoria"

        return None

# ========================================================
# PENSAMIENTO
# ========================================================

    def pensar(self, entrada):
        fast_task = self._intencion_rapida(entrada)

        vector = self.codificador.codificar(
            entrada
        )

        if fast_task is not None:
            ruta = {
                "task": fast_task,
                "confidence": 0.995,
                "probabilities": {
                    fast_task: 0.995
                }
            }
        else:
            ruta = self.router.route(
                entrada,
                vector
            )

        recuerdos = self.memoria_episodica.buscar(
            vector,
            top_k=self.cfg.get(
                "memory_retrieval_top_k",
                8
            )
        )

        # Reordenamiento lÃ©xico.
        if isinstance(entrada, str) and recuerdos:
            q_tokens = set(
                self.codificador.vocab.tokenizar(
                    _sin_tildes(entrada)
                )
            )

            for item in recuerdos:
                mem_text = str(
                    item["memory"].get("entrada") or ""
                )

                m_tokens = set(
                    self.codificador.vocab.tokenizar(
                        _sin_tildes(mem_text)
                    )
                )

                overlap = (
                    len(q_tokens & m_tokens)
                    /
                    max(
                        1,
                        len(q_tokens | m_tokens)
                    )
                )

                item["score"] = (
                    0.65 * item["score"]
                    +
                    0.35 * overlap
                )

            recuerdos.sort(
                key=lambda x: x["score"],
                reverse=True
            )

        mejor_recuerdo = (
            recuerdos[0]
            if recuerdos
            else None
        )

        return {
            "vector": vector,
            "task": ruta["task"],
            "confidence": ruta["confidence"],
            "probabilities": ruta["probabilities"],
            "memories": recuerdos,
            "best_memory": mejor_recuerdo
        }

# ========================================================
# APRENDIZAJE
# ========================================================

    def aprender(
        self,
        entrada,
        salida,
        tarea=None,
        importancia=1.0,
        confianza=1.0,
        lr=None
    ):
        with self._lock:
            vector_in = self.codificador.codificar(
                entrada
            )

            vector_target = self.codificador.codificar(
                salida
            )

            pensamiento = self.pensar(
                entrada
            )

            if tarea is None:
                tarea = pensamiento["task"]

            lr_final = (
                lr
                or self.cfg["learning_rate"]
            )

            self.router.train(
                vector_in,
                tarea,
                lr_final
            )

            loss = self.brain.train_batch(
                vector_in[None, :],
                vector_target[None, :],
                lr_final,
                self.cfg["gradient_clip"]
            )

            self.memoria_episodica.agregar(
                vector_in,
                vector_target,
                entrada=entrada,
                respuesta=salida,
                tarea=tarea,
                importancia=importancia,
                confianza=confianza
            )

            self.loss_history.append(
                loss
            )

            self.global_step += 1

            return {
                "loss": loss,
                "task": tarea,
                "confidence": pensamiento["confidence"],
                "step": self.global_step
            }

    def aprender_batch(
        self,
        ejemplos,
        lr=None
    ):
        with self._lock:
            X = np.asarray([
                self.codificador.codificar(e)
                for e, _ in ejemplos
            ])

            Y = np.asarray([
                self.codificador.codificar(s)
                for _, s in ejemplos
            ])

            loss = self.brain.train_batch(
                X,
                Y,
                lr or self.cfg["learning_rate"],
                self.cfg["gradient_clip"]
            )

            self.global_step += 1

            self.loss_history.append(
                loss
            )

            return loss

# ========================================================
# CONOCIMIENTO LOCAL
# ========================================================

    def _contexto_conocimiento(
        self,
        texto: str
    ):
        if not isinstance(texto, str):
            return "", []

        try:
            resultado = self.conocimiento.ejecutar(
                texto,
                top_k=self.cfg.get(
                    "knowledge_top_k",
                    3
                )
            )
        except Exception as exc:
            logger.debug(
                "BÃºsqueda de conocimiento fallÃ³: %s",
                exc
            )
            return "", []

        if not resultado:
            return "", []

        contexto = resultado.get(
            "contexto",
            ""
        )

        documentos = resultado.get(
            "resultados",
            []
        )

        if not contexto:
            return "", []

        fuentes = [
            documento.get("titulo")
            for documento in documentos
            if documento.get("titulo")
        ]

        bloque = (
            "Conocimiento local recuperado de la "
            "base de conocimiento de Ajolote:\n\n"
            +
            contexto
        )

        return bloque, fuentes

# ========================================================
# DECISIÃ“N PLAN B: CONOCIMIENTO LOCAL â†’ WEB
# ========================================================

    def _debe_buscar_web(
        self,
        texto: str,
        contexto_conocimiento: str,
    ):
        """
        Decide si Ajolote debe consultar la web.

        La web se usa si:

        1. El usuario pidiÃ³ explÃ­citamente informaciÃ³n web.
        2. No existe conocimiento local relevante.
        """

        if not isinstance(texto, str):
            return False

        if not self.cfg.get(
            "web",
            {}
        ).get(
            "enabled",
            True
        ):
            return False

        if self._necesita_datos_web(texto):
            return True

        return not bool(contexto_conocimiento)

# ========================================================
# WEB
# ========================================================

    _PISTAS_WEB = (
        "internet",
        "en la web",
        "busca en la web",
        "bÃºscalo",
        "noticias",
        "Ãºltima hora",
        "hoy",
        "ahora mismo",
        "actual",
        "actualmente",
        "precio de",
        "cotizaciÃ³n",
        "clima en",
        "segÃºn internet",
        "quÃ© estÃ¡ pasando",
        "quÃ© pasÃ³ con",
    )

    def _necesita_datos_web(
        self,
        texto: str
    ):
        if not self.cfg.get(
            "web",
            {}
        ).get(
            "enabled",
            True
        ):
            return False

        texto_low = texto.lower()

        return any(
            pista in texto_low
            for pista in self._PISTAS_WEB
        )

    def _contexto_web(self, texto: str):
        try:
            resultados = (
                self.web.buscar_duckduckgo(texto)
            )
        except Exception as exc:
            logger.debug(
                "BÃºsqueda web fallÃ³: %s",
                exc
            )
            return "", []

        if not resultados:
            return "", []

        lineas = []
        fuentes = []

        for r in resultados:
            lineas.append(
                f"- {r['titulo']}: "
                f"{r['snippet']} "
                f"({r['url']})"
            )

            fuentes.append(
                r["url"]
            )

        bloque = (
            "Resultados de una bÃºsqueda web reciente:\n"
            +
            "\n".join(lineas)
        )

        return bloque, fuentes

# ========================================================
# MENSAJES PARA OLLAMA
# ========================================================

    def _construir_mensajes(
        self,
        texto,
        tarea,
        confianza,
        pensamiento,
        contexto_web="",
        contexto_conocimiento=""
    ):
        recuerdos_relevantes = []

        for item in pensamiento["memories"][:4]:
            mem = item["memory"]

            if (
                mem.get("entrada") is not None
                and mem.get("respuesta") is not None
            ):
                recuerdos_relevantes.append(
                    f'- Antes hablaron de: '
                    f'"{mem.get("entrada")}" '
                    f'-> "{mem.get("respuesta")}"'
                )

        contexto_memoria = (
            "\n".join(
                recuerdos_relevantes
            )
            if recuerdos_relevantes
            else "(sin recuerdos relevantes para este mensaje)"
        )

        partes_system = [
            self.cfg.get(
                "system_personality",
                "Eres Ajolote, un asistente local."
            ),
            (
                f"Tarea detectada por el router: "
                f"{tarea} "
                f"(confianza {confianza:.2f})"
            ),
            (
                "Memoria episÃ³dica relevante:\n"
                f"{contexto_memoria}"
            ),
        ]

        # ====================================================
        # CONOCIMIENTO LOCAL
        # ====================================================

        if contexto_conocimiento:
            partes_system.append(
                contexto_conocimiento
                +
                "\n\nUsa este conocimiento local como "
                "fuente principal cuando sea relevante. "
                "No inventes datos que contradigan el "
                "contenido recuperado."
            )

        # ====================================================
        # WEB
        # ====================================================

        if contexto_web:
            partes_system.append(
                contexto_web
                +
                "\n\nUsa estos resultados solo si son "
                "relevantes. Si los usas, menciona de "
                "forma natural que la informaciÃ³n viene "
                "de una bÃºsqueda reciente."
            )

        system_prompt = "\n\n".join(
            partes_system
        )

        mensajes = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]

        mensajes.extend(
            self.conversacion.mensajes()
        )

        mensajes.append(
            {
                "role": "user",
                "content": texto
            }
        )

        return mensajes

# ========================================================
# CONVERSACIÃ“N
# ========================================================

    def conversar(self, texto):
        return self._conversar_impl(
            texto
        )

    def conversar_stream(
        self,
        texto
    ):
        math_result = self._matematica_rapida(
            texto
        )

        if math_result is not None:
            self._registrar_respuesta(
                texto,
                math_result["respuesta_txt"],
                "matematica",
                1.2
            )

            yield math_result["respuesta_txt"]
            return

        if not isinstance(texto, str):
            result = self._conversar_impl(
                texto,
                ya_transmitido=True
            )

            if isinstance(
                result.get("respuesta"),
                str
            ):
                yield result["respuesta"]

            return

        key = _sin_tildes(
            texto.lower()
        ).strip()

        cached = self.respuesta_cache.get(
            key
        )

        if cached is not None:
            self._registrar_respuesta(
                texto,
                cached,
                "memoria",
                1.0
            )

            yield cached
            return

        if (
            self.memoria_conversacional.parece_correccion(texto)
            and self.conversacion.turnos
        ):
            prev = next(
                (
                    x["content"]
                    for x in reversed(
                        self.conversacion.turnos
                    )
                    if x["role"] == "assistant"
                ),
                None
            )

            if prev:
                self.memoria_conversacional.aprender_correccion(
                    prev,
                    texto
                )

        self.memoria_trabajo.agregar(
            f"Usuario: {texto}"
        )

        pensamiento = self.pensar(
            texto
        )

        tarea = pensamiento["task"]
        confianza = pensamiento["confidence"]

        recuerdo = pensamiento.get(
            "best_memory"
        )

        if (
            tarea == "memoria"
            or (
                recuerdo
                and recuerdo["score"] > 0.78
            )
        ) and recuerdo:
            respuesta = recuerdo["memory"].get(
                "respuesta"
            )

            if isinstance(
                respuesta,
                str
            ):
                self.respuesta_cache.set(
                    key,
                    respuesta
                )

                self._registrar_respuesta(
                    texto,
                    respuesta,
                    "memoria",
                    1.2
                )

                yield respuesta
                return

        # ====================================================
        # CONOCIMIENTO LOCAL
        # ====================================================

        contexto_conocimiento, fuentes_conocimiento = (
            self._contexto_conocimiento(texto)
        )

        # ====================================================
        # WEB
        # ====================================================

        contexto_web, fuentes_web = (
            self._contexto_web(texto)
            if self._debe_buscar_web(
                texto,
                contexto_conocimiento
            )
            else ("", [])
        )

        # ====================================================
        # GENERACIÃ“N LOCAL
        # ====================================================

        if isinstance(texto, str):
            contexto_web, fuentes_web = (
                self._contexto_web(texto)
                if self._debe_buscar_web(
                    texto,
                    contexto_conocimiento
                )
                else ("", [])
            )

            advertencia_conocimiento = ""

            if not fuentes_conocimiento:
                advertencia_conocimiento = (
                    "âš ï¸ No encontrÃ© informaciÃ³n relevante en la "
                    "base de conocimiento local. Esta informaciÃ³n "
                    "puede ser errÃ³nea, favor de verificar."
                )

            mensajes = self._construir_mensajes(
                texto,
                tarea,
                confianza,
                pensamiento,
                contexto_web,
                contexto_conocimiento
            )

            piezas = list(
                self.generador.generar_stream(
                    mensajes
                )
            )

            respuesta_local = (
                "".join(piezas).strip()
                if piezas
                else None
            )

            if respuesta_local:
                prefijo = []

                if advertencia_conocimiento:
                    prefijo.append(
                        advertencia_conocimiento
                    )

                if fuentes_web:
                    prefijo.append(
                        "âš ï¸ Esta informaciÃ³n no ha sido 100% "
                        "verificada. Ajolote puede cometer errores."
                    )

                if prefijo:
                    respuesta_local = (
                        "\n\n".join(prefijo)
                        + "\n\n"
                        + respuesta_local
                    )

                if fuentes_web:
                    respuesta_local += (
                        "\n\nFuentes: "
                        +
                        ", ".join(
                            fuentes_web[:3]
                        )
                    )

                self.respuesta_cache.set(
                    key,
                    respuesta_local
                )

                self._registrar_respuesta(
                    texto,
                    respuesta_local,
                    tarea,
                    max(
                        0.70,
                        confianza
                    )
                )

            else:
                fallback = (
                    "No tengo el modelo de lenguaje local "
                    "disponible ahora mismo "
                    "(Â¿estÃ¡ Ollama corriendo?), "
                    "asÃ­ que no puedo conversar libremente. "
                    "SÃ­ puedo ayudarte con cÃ¡lculos y memoria."
                )

                self._registrar_respuesta(
                    texto,
                    fallback,
                    tarea,
                    confianza
                )

                yield fallback

# ========================================================
# CONVERSACIÃ“N INTERNA
# ========================================================

    def _registrar_respuesta(
        self,
        texto,
        respuesta,
        tarea="general",
        importancia=0.8
    ):
        self.memoria_trabajo.agregar(
            f"Ajolote: {respuesta}"
        )

        if (
            isinstance(texto, str)
            and isinstance(respuesta, str)
        ):
            self.conversacion.agregar_usuario(
                texto
            )

            self.conversacion.agregar_asistente(
                respuesta
            )

            self.memoria_conversacional.registrar_turno(
                texto,
                respuesta,
                tarea,
                importancia
            )

    def _matematica_rapida(
        self,
        texto
    ):
        if not isinstance(texto, str):
            return None

        expr = self._extraer_expresion_matematica(
            texto
        )

        if expr is None:
            normal = _sin_tildes(
                texto.lower()
            )

            if not any(
                p in normal
                for p in (
                    "simplifica",
                    "factoriza",
                    "deriva",
                    "integra",
                    "ecuacion"
                )
            ) and "=" not in texto:
                return None

            expr = texto.strip()

        key = (
            _sin_tildes(
                expr.lower()
            )
            .replace(" ", "")
        )

        cached = self.math_cache.get(
            key
        )

        if cached is not None:
            return cached

        try:
            op = MotorAlgebraico.operar(
                expr
            )

            r = op["resultado"]

            respuesta = self._formatear_matematica(
                r
            )

            result = {
                "respuesta": r,
                "respuesta_txt": respuesta,
                "task": "matematica",
                "confidence": 0.9999,
                "source": "motor_algebraico"
            }

            self.math_cache.set(
                key,
                result
            )

            return result

        except Exception as exc:
            logger.debug(
                "Motor algebraico rechazÃ³ '%s': %s",
                texto,
                exc
            )

            return None

    @staticmethod
    def _formatear_matematica(
        resultado
    ):
        try:
            if sp is not None:
                if getattr(
                    resultado,
                    "is_Integer",
                    False
                ):
                    return str(
                        int(resultado)
                    )

                if getattr(
                    resultado,
                    "is_Rational",
                    False
                ):
                    return str(
                        resultado
                    )

                if getattr(
                    resultado,
                    "is_Float",
                    False
                ):
                    valor = float(
                        resultado
                    )

                    return (
                        str(
                            int(valor)
                        )
                        if valor.is_integer()
                        else str(valor)
                    )

        except Exception:
            pass

        return str(resultado)

    def _conversar_impl(
        self,
        texto,
        ya_transmitido: bool = False
    ):
        math_result = self._matematica_rapida(
            texto
        )

        if math_result is not None:
            respuesta_txt = (
                math_result["respuesta_txt"]
            )

            self.memoria_trabajo.agregar(
                f"Usuario: {texto}"
            )

            self.memoria_trabajo.agregar(
                f"Ajolote: {respuesta_txt}"
            )

            if isinstance(texto, str):
                self.conversacion.agregar_usuario(
                    texto
                )

                self.conversacion.agregar_asistente(
                    respuesta_txt
                )

                self.memoria_conversacional.registrar_turno(
                    texto,
                    respuesta_txt,
                    "matematica",
                    1.2
                )

            return math_result

        if isinstance(texto, str):
            self.memoria_trabajo.agregar(
                f"Usuario: {texto}"
            )

            if (
                self.memoria_conversacional.parece_correccion(texto)
                and self.conversacion.turnos
            ):
                prev = next(
                    (
                        x["content"]
                        for x in reversed(
                            self.conversacion.turnos
                        )
                        if x["role"] == "assistant"
                    ),
                    None
                )

                if prev:
                    self.memoria_conversacional.aprender_correccion(
                        prev,
                        texto
                    )

        pensamiento = self.pensar(
            texto
        )

        tarea = pensamiento["task"]
        confianza = pensamiento["confidence"]

        # ====================================================
        # ELECTRÃ“NICA DETERMINISTA
        # ====================================================

        if (
            tarea == "electronica"
            and isinstance(texto, dict)
        ):
            resultado = self.motor.diagnosticar(
                texto.get("V"),
                texto.get("R"),
                texto.get("I"),
                texto.get("P")
            )

            return {
                "respuesta": resultado,
                "task": tarea,
                "confidence": resultado["confianza"],
                "source": "motor_simbolico"
            }

        # ====================================================
        # MEMORIA
        # ====================================================

        if (
            tarea == "memoria"
            or (
                pensamiento["best_memory"] is not None
                and pensamiento["best_memory"]["score"] > 0.6
            )
        ):
            recuerdo = pensamiento["best_memory"]

            if (
                recuerdo
                and recuerdo["score"] > 0.6
            ):
                memory = recuerdo["memory"]

                respuesta_txt = memory.get(
                    "respuesta"
                )

                if isinstance(
                    respuesta_txt,
                    str
                ):
                    self.memoria_trabajo.agregar(
                        f"Ajolote: {respuesta_txt}"
                    )

                    if isinstance(
                        texto,
                        str
                    ):
                        self.conversacion.agregar_usuario(
                            texto
                        )

                        self.conversacion.agregar_asistente(
                            respuesta_txt
                        )

                return {
                    "respuesta": respuesta_txt,
                    "task": tarea,
                    "confidence": min(
                        0.99,
                        recuerdo["score"]
                    ),
                    "source": "memoria"
                }

        # ====================================================
        # CONOCIMIENTO LOCAL
        # ====================================================

        contexto_conocimiento, fuentes_conocimiento = (
            self._contexto_conocimiento(texto)
            if isinstance(texto, str)
            else ("", [])
        )

        # ====================================================
        # GENERACIÃ“N LOCAL
        # ====================================================

        if isinstance(texto, str):
            contexto_web, fuentes_web = (
                self._contexto_web(texto)
                if self._debe_buscar_web(
                    texto,
                    contexto_conocimiento
                )
                else ("", [])
            )

            mensajes = self._construir_mensajes(
                texto,
                tarea,
                confianza,
                pensamiento,
                contexto_web,
                contexto_conocimiento
            )

            piezas = list(
                self.generador.generar_stream(
                    mensajes
                )
            )

            respuesta_local = (
                "".join(piezas).strip()
                if piezas
                else None
            )

            if respuesta_local and fuentes_web:
                respuesta_local = (
                    "âš ï¸ Esta informaciÃ³n no ha sido 100% "
                    "verificada. Ajolote puede cometer errores."
                    "\n\n"
                    + respuesta_local
                )

            if respuesta_local:
                if fuentes_web:
                    fuentes_texto = (
                        "\n\nFuentes: "
                        +
                        ", ".join(
                            fuentes_web[:3]
                        )
                    )

                    respuesta_local += (
                        fuentes_texto
                    )

                vector_respuesta = (
                    self.codificador.codificar(
                        respuesta_local
                    )
                )

                self.memoria_episodica.agregar(
                    pensamiento["vector"],
                    vector_respuesta,
                    entrada=texto,
                    respuesta=respuesta_local,
                    tarea=tarea,
                    importancia=0.8,
                    confianza=max(
                        0.70,
                        confianza
                    ),
                )

                self.memoria_trabajo.agregar(
                    f"Ajolote: {respuesta_local}"
                )

                self.conversacion.agregar_usuario(
                    texto
                )

                self.conversacion.agregar_asistente(
                    respuesta_local
                )

                if self.memoria_conversacional.parece_correccion(
                    texto
                ):
                    self.memoria_conversacional.registrar_turno(
                        texto,
                        respuesta_local,
                        tarea,
                        2.0
                    )

                return {
                    "respuesta": respuesta_local,
                    "task": tarea,
                    "confidence": max(
                        0.70,
                        confianza
                    ),
                    "source": (
                        "generador_local_stream"
                        if ya_transmitido
                        else "generador_local"
                    ),
                }

            # =================================================
            # FALLBACK
            # =================================================

            if contexto_web:
                respuesta_txt = (
                    "âš ï¸ Esta informaciÃ³n no ha sido 100% "
                    "verificada. Ajolote puede cometer errores."
                    "\n\n"
                    "No tengo el modelo de lenguaje local "
                    "para redactar esto, pero esto es lo que "
                    "encontrÃ© en una bÃºsqueda:\n\n"
                    +
                    contexto_web
                )

            elif contexto_conocimiento:
                respuesta_txt = (
                    "No tengo el modelo de lenguaje local "
                    "disponible para redactar una respuesta, "
                    "pero encontrÃ© esta informaciÃ³n en mi "
                    "base de conocimiento:\n\n"
                    +
                    contexto_conocimiento
                )

            elif not self.generador.disponible():
                respuesta_txt = (
                    "No tengo el modelo de lenguaje local "
                    "disponible ahora mismo "
                    "(Â¿estÃ¡ Ollama corriendo?), "
                    "asÃ­ que no puedo conversar libremente. "
                    "SÃ­ puedo ayudarte con cÃ¡lculos, "
                    "electrÃ³nica o lo que tenga en memoria."
                )

            else:
                respuesta_txt = (
                    "El modelo de lenguaje local no devolviÃ³ "
                    "una respuesta esta vez. "
                    "Â¿Puedes reformular el mensaje?"
                )

            self.memoria_trabajo.agregar(
                f"Ajolote: {respuesta_txt}"
            )

            return {
                "respuesta": respuesta_txt,
                "task": tarea,
                "confidence": confianza,
                "source": "fallback_texto"
            }

        # ====================================================
        # ENTRADA NO TEXTUAL
        # ====================================================

        return {
            "respuesta": (
                "No tengo una forma determinista "
                "de responder a esta entrada."
            ),
            "task": tarea,
            "confidence": confianza,
            "source": "fallback_no_texto"
        }

# ========================================================
# MEMORIA
# ========================================================

    def recordar(
        self,
        pista,
        top_k=5
    ):
        vector = self.codificador.codificar(
            pista
        )

        return self.memoria_episodica.buscar(
            vector,
            top_k
        )

    def aprender_concepto(
        self,
        concepto,
        datos=None
    ):
        self.memoria_semantica.agregar_concepto(
            concepto,
            datos
        )

    def relacionar(
        self,
        sujeto,
        relacion,
        objeto
    ):
        self.memoria_semantica.relacionar(
            sujeto,
            relacion,
            objeto
        )

    def consolidar_memoria(self):
        with self._lock:
            umbral = self.cfg.get(
                "consolidation_similarity",
                0.97
            )

            fusionados = (
                self.memoria_episodica.consolidar_memoria(
                    umbral
                )
            )

            logger.info(
                "ConsolidaciÃ³n: %d recuerdos fusionados/eliminados",
                fusionados
            )

            return fusionados

# ========================================================
# ESTADO
# ========================================================

    def estado(self):
        ultima_loss = (
            self.loss_history[-1]
            if self.loss_history
            else None
        )

        return {
            "version": self.VERSION,
            "step": self.global_step,
            "memorias": len(
                self.memoria_episodica.memories
            ),
            "conceptos": len(
                self.memoria_semantica.nodes
            ),
            "relaciones": len(
                self.memoria_semantica.relations
            ),
            "plugins": list(
                self.herramientas.tools.keys()
            ),
            "ultima_loss": ultima_loss,
            "ollama_disponible": (
                self.generador.disponible()
            ),
            "turnos_en_contexto": len(
                self.conversacion.turnos
            ),
            "cache_matematica": len(
                self.math_cache.data
            ),
            "cache_respuestas": len(
                self.respuesta_cache.data
            ),
            "motor_algebraico": sp is not None,
        }

# ========================================================
# GUARDAR
# ========================================================

    def guardar(
        self,
        carpeta="ajolote_core"
    ):
        root = Path(carpeta)

        brain_dir = root / "brain"
        memory_dir = root / "memory"
        plugin_dir = root / "plugins"

        for d in (
            brain_dir,
            memory_dir,
            plugin_dir
        ):
            d.mkdir(
                parents=True,
                exist_ok=True
            )

        model_data = {
            f"layer_{i}": layer.save()
            for i, layer in enumerate(
                self.brain.layers
            )
        }

        _guardar_json_atomico(
            brain_dir / "model.json",
            model_data
        )

        _guardar_json_atomico(
            brain_dir / "router.json",
            self.router.save()
        )

        self.memoria_episodica.save(
            memory_dir / "episodic.json"
        )

        self.memoria_semantica.save(
            memory_dir / "semantic.json"
        )

        vocab = {
            w: v.tolist()
            for w, v
            in self.codificador.vocab.embeddings.items()
        }

        _guardar_json_atomico(
            memory_dir / "vocab.json",
            vocab
        )

        estado = self.estado()

        estado["loss_history"] = (
            self.loss_history[-1000:]
        )

        estado["working_memory"] = (
            self.memoria_trabajo.items
        )

        estado["conversacion"] = (
            self.conversacion.mensajes()
        )

        _guardar_json_atomico(
            root / "state.json",
            estado,
            indent=2,
            ensure_ascii=False
        )

        _guardar_json_atomico(
            plugin_dir / "registry.json",
            self.herramientas.listar(),
            indent=2,
            ensure_ascii=False
        )

        logger.info(
            "AJOLOTE V%s guardado en %s",
            self.VERSION,
            carpeta
        )

# ========================================================
# CARGAR
# ========================================================

    def cargar(
        self,
        carpeta="ajolote_core"
    ):
        root = Path(carpeta)

        brain_dir = root / "brain"
        memory_dir = root / "memory"

        model_path = (
            brain_dir / "model.json"
        )

        if model_path.exists():
            with open(
                model_path,
                "r",
                encoding="utf-8"
            ) as f:
                model_data = json.load(f)

            for i, layer in enumerate(
                self.brain.layers
            ):
                layer.load(
                    model_data[f"layer_{i}"]
                )

        router_path = (
            brain_dir / "router.json"
        )

        if router_path.exists():
            with open(
                router_path,
                "r",
                encoding="utf-8"
            ) as f:
                self.router.load(
                    json.load(f)
                )

        self.memoria_episodica.load(
            memory_dir / "episodic.json"
        )

        self.memoria_semantica.load(
            memory_dir / "semantic.json"
        )

        vocab_path = (
            memory_dir / "vocab.json"
        )

        if vocab_path.exists():
            with open(
                vocab_path,
                "r",
                encoding="utf-8"
            ) as f:
                vocab = json.load(f)

            self.codificador.vocab.embeddings = {
                w: np.array(v)
                for w, v in vocab.items()
            }

        state_path = (
            root / "state.json"
        )

        if state_path.exists():
            with open(
                state_path,
                "r",
                encoding="utf-8"
            ) as f:
                state = json.load(f)

            self.global_step = state.get(
                "step",
                0
            )

            self.loss_history = state.get(
                "loss_history",
                []
            )

            self.memoria_trabajo.items = (
                state.get(
                    "working_memory",
                    []
                )
            )

            self.conversacion.turnos = (
                state.get(
                    "conversacion",
                    []
                )
            )

        logger.info(
            "AJOLOTE V%s restaurado desde %s",
            self.VERSION,
            carpeta
        )

# ========================================================
# CHECKPOINT
# ========================================================

    def checkpoint(self):
        path = (
            f"checkpoints/step_{self.global_step}"
        )

        self.guardar(
            path
        )

        return path



