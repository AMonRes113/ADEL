
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any

from .markdown import MarkdownKnowledge
from .buscador import BuscadorKnowledge
from .conocimiento import ConocimientoAjolote


class HerramientaConocimiento:
    """
    Herramienta de acceso a la base de conocimiento de Ajolote.

    Esta clase funciona como una interfaz sencilla entre Ajolote
    y el sistema de conocimiento.
    """

    def __init__(self, vault_path: str | Path):
        self.vault_path = Path(vault_path)

        # Capa de lectura
        self.knowledge = MarkdownKnowledge(self.vault_path)

        # Capa de búsqueda y ranking
        self.buscador = BuscadorKnowledge(self.knowledge)

        # Capa de conocimiento
        self.conocimiento = ConocimientoAjolote(self.buscador)

    def ejecutar(
        self,
        consulta: str,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """
        Ejecuta una consulta sobre la base de conocimiento.

        Devuelve los documentos relevantes y el contexto
        preparado para que otro componente pueda utilizarlo.
        """

        if not consulta or not consulta.strip():
            return {
                "consulta": consulta,
                "resultados": [],
                "contexto": "",
            }

        return self.conocimiento.consultar(
            consulta,
            top_k=top_k,
        )

