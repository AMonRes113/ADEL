
from __future__ import annotations

from typing import Dict, List


class BuscadorKnowledge:
    """Motor de búsqueda y ranking para la base de conocimiento."""

    def __init__(self, knowledge):
        self.knowledge = knowledge

    def buscar(
        self,
        consulta: str,
        top_k: int = 3,
    ) -> List[Dict[str, str]]:
        """
        Busca conocimiento relevante y devuelve los mejores resultados.

        Parámetros:
            consulta: pregunta o texto que se quiere buscar.
            top_k: cantidad máxima de documentos que se devolverán.
        """

        if top_k <= 0:
            return []

        resultados = self.knowledge.buscar(consulta)

        return resultados[:top_k]

