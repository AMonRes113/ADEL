from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Dict, List


class MarkdownKnowledge:
    """Lector, fragmentador y buscador básico de documentos Markdown."""

    STOPWORDS = {
        "a", "al", "con", "de", "del", "el", "en", "es",
        "la", "las", "lo", "los", "para", "por", "que",
        "se", "un", "una", "y", "o", "como",
        "cual", "donde",
        "puedo", "quiero", "usar", "usando", "sobre",
        "segun", "según"
    }

    def __init__(self, vault_path: str | Path):
        self.vault_path = Path(vault_path)

    @staticmethod
    def normalizar_texto(texto: str) -> str:
        texto = texto.lower()
        texto = unicodedata.normalize("NFD", texto)
        texto = "".join(
            caracter
            for caracter in texto
            if unicodedata.category(caracter) != "Mn"
        )
        return texto

    def cargar_documentos(self) -> List[Dict[str, str]]:
        documentos = []

        if not self.vault_path.exists():
            return documentos

        for archivo in self.vault_path.rglob("*.md"):
            try:
                contenido = archivo.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue

            fragmentos = self.fragmentar_markdown(
                contenido,
                archivo.stem,
                str(archivo),
            )

            documentos.extend(fragmentos)

        return documentos

    def fragmentar_markdown(
        self,
        contenido: str,
        titulo_archivo: str,
        ruta: str,
    ) -> List[Dict[str, str]]:
        """
        Divide un Markdown en fragmentos utilizando encabezados.

        Los documentos pequeños también pasan por aquí, pero normalmente
        terminan como un único fragmento.
        """

        lineas = contenido.splitlines()

        fragmentos = []
        encabezado_actual = titulo_archivo
        contenido_actual = []

        patron_encabezado = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")

        def guardar_fragmento():
            texto = "\n".join(contenido_actual).strip()

            if not texto:
                return

            fragmentos.append(
                {
                    "titulo": encabezado_actual,
                    "contenido": texto,
                    "ruta": ruta,
                }
            )

        for linea in lineas:
            coincidencia = patron_encabezado.match(linea)

            if coincidencia:
                guardar_fragmento()

                encabezado_actual = coincidencia.group(1).strip()
                contenido_actual = [linea]

            else:
                contenido_actual.append(linea)

        guardar_fragmento()

        return fragmentos

    def buscar(self, consulta: str) -> List[Dict[str, str]]:
        consulta_normalizada = self.normalizar_texto(
            consulta
        ).strip()

        if not consulta_normalizada:
            return []

        palabras = [
            palabra.strip(".,;:!?¿¡()[]{}\"'")
            for palabra in consulta_normalizada.split()
        ]

        palabras = [
            palabra
            for palabra in palabras
            if palabra and palabra not in self.STOPWORDS
        ]

        if not palabras:
            return []

        resultados = []

        for documento in self.cargar_documentos():
            titulo = self.normalizar_texto(
                documento["titulo"]
            )

            contenido = self.normalizar_texto(
                documento["contenido"]
            )

            coincidencias = 0
            puntuacion = 0

            for palabra in palabras:
                if palabra in titulo:
                    coincidencias += 1
                    puntuacion += 3

            for palabra in palabras:
                if palabra in contenido:
                    coincidencias += 1
                    puntuacion += 1

            if consulta_normalizada in contenido:
                puntuacion += 5

            total_palabras = len(palabras)

            if total_palabras == 1:
                relevante = coincidencias >= 1

            elif total_palabras == 2:
                relevante = coincidencias >= 2

            else:
                porcentaje = coincidencias / total_palabras
                relevante = (
                    coincidencias >= 2
                    and porcentaje >= 0.30
                )

            if relevante:
                resultado = documento.copy()

                resultado["coincidencias"] = str(
                    coincidencias
                )

                resultado["puntuacion"] = str(
                    puntuacion
                )

                resultados.append(resultado)

        resultados.sort(
            key=lambda documento: int(
                documento["puntuacion"]
            ),
            reverse=True,
        )

        return resultados