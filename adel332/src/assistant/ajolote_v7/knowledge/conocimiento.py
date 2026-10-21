
from __future__ import annotations

from typing import Dict, List


class ConocimientoAjolote:
    """Capa de acceso al conocimiento de Ajolote."""

    def __init__(self, buscador):
        self.buscador = buscador

    def buscar(
        self,
        consulta: str,
        top_k: int = 3,
    ) -> List[Dict[str, str]]:
        """
        Busca los documentos más relevantes para una consulta.
        """

        return self.buscador.buscar(
            consulta,
            top_k=top_k,
        )

    def construir_contexto(
        self,
        resultados: List[Dict[str, str]],
    ) -> str:
        """
        Convierte los documentos recuperados en un contexto
        que pueda utilizar un modelo generativo.
        """

        if not resultados:
            return ""

        fragmentos = []

        for documento in resultados:
            fragmentos.append(
                f"### {documento['titulo']}\n"
                f"{documento['contenido']}"
            )

        return "\n\n".join(fragmentos)

    def consultar(
        self,
        consulta: str,
        top_k: int = 3,
    ) -> Dict[str, object]:
        """
        Realiza una consulta completa sobre la base de conocimiento.

        Devuelve:
            - consulta original
            - documentos encontrados
            - contexto combinado
        """

        resultados = self.buscar(
            consulta,
            top_k=top_k,
        )

        contexto = self.construir_contexto(resultados)

        return {
            "consulta": consulta,
            "resultados": resultados,
            "contexto": contexto,
        }

