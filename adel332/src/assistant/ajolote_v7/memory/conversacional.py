from __future__ import annotations
import re
from ..utils import _sin_tildes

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

