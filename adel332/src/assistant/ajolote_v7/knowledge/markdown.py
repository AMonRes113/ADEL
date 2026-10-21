from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Dict, List


class MarkdownKnowledge:
    """Lector, fragmentador y buscador de conocimiento Markdown."""

    STOPWORDS = {
        "a", "al", "con", "de", "del", "el", "en", "es",
        "la", "las", "lo", "los", "para", "por", "que",
        "se", "un", "una", "y", "o", "como",
        "cual", "cuales", "donde",
        "puedo", "quiero", "usar", "usando", "sobre",
        "segun", "según",
        "quien", "quién",
        "fue", "ser", "son", "es", "hay",
        "esta", "este", "estas", "estos",
        "del", "al",
    }

    MAX_CHUNK_CHARS = 3500
    MIN_CHUNK_CHARS = 500

    def __init__(self, vault_path: str | Path):
        self.vault_path = Path(vault_path)

    @staticmethod
    def normalizar_texto(texto: str) -> str:
        """
        Normaliza texto para facilitar la búsqueda.

        Convierte a minúsculas y elimina acentos,
        pero conserva las letras y números.
        """
        texto = texto.lower()
        texto = unicodedata.normalize("NFD", texto)

        return "".join(
            caracter
            for caracter in texto
            if unicodedata.category(caracter) != "Mn"
        )

    @staticmethod
    def extraer_palabras(texto: str) -> List[str]:
        """
        Extrae palabras completas del texto.

        Se usa búsqueda por tokens en lugar de 'palabra in texto'
        para evitar falsos positivos por subcadenas.
        """
        texto = MarkdownKnowledge.normalizar_texto(texto)

        return re.findall(
            r"\b[a-z0-9ñü]+\b",
            texto,
        )

    def cargar_documentos(self) -> List[Dict[str, str]]:
        documentos = []

        if not self.vault_path.exists():
            return documentos

        for archivo in self.vault_path.rglob("*.md"):
            try:
                contenido = archivo.read_text(
                    encoding="utf-8"
                )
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
        Divide un Markdown en chunks útiles para recuperación.

        Primero detecta secciones mediante encabezados.
        Después combina secciones pequeñas y divide las demasiado grandes.
        """
        secciones = self._extraer_secciones(
            contenido,
            titulo_archivo,
        )

        chunks = []
        acumulado = ""
        titulo_acumulado = titulo_archivo

        for titulo, texto in secciones:
            texto = texto.strip()

            if not texto:
                continue

            bloque = (
                f"{titulo}\n\n"
                f"{texto}"
            ).strip()

            if not acumulado:
                acumulado = bloque
                titulo_acumulado = titulo

            elif (
                len(acumulado)
                + len(bloque)
                + 2
                <= self.MAX_CHUNK_CHARS
            ):
                acumulado += (
                    "\n\n"
                    + bloque
                )

            else:
                if len(acumulado) >= self.MIN_CHUNK_CHARS:
                    chunks.append(
                        self._crear_fragmento(
                            titulo_acumulado,
                            acumulado,
                            ruta,
                        )
                    )

                    acumulado = bloque
                    titulo_acumulado = titulo

                else:
                    acumulado += (
                        "\n\n"
                        + bloque
                    )

                    if len(acumulado) >= self.MAX_CHUNK_CHARS:
                        partes = self._dividir_texto(
                            acumulado
                        )

                        for indice, parte in enumerate(
                            partes,
                            start=1,
                        ):
                            chunks.append(
                                self._crear_fragmento(
                                    f"{titulo_acumulado} "
                                    f"(parte {indice})",
                                    parte,
                                    ruta,
                                )
                            )

                        acumulado = ""
                        titulo_acumulado = titulo

        if acumulado.strip():
            partes = self._dividir_texto(
                acumulado
            )

            for indice, parte in enumerate(
                partes,
                start=1,
            ):
                if len(partes) == 1:
                    titulo = titulo_acumulado
                else:
                    titulo = (
                        f"{titulo_acumulado} "
                        f"(parte {indice})"
                    )

                chunks.append(
                    self._crear_fragmento(
                        titulo,
                        parte,
                        ruta,
                    )
                )

        return chunks

    def _extraer_secciones(
        self,
        contenido: str,
        titulo_archivo: str,
    ) -> List[tuple[str, str]]:
        """Extrae secciones delimitadas por encabezados Markdown."""

        lineas = contenido.splitlines()
        secciones = []

        titulo_actual = titulo_archivo
        contenido_actual = []

        # Acepta:
        # # Titulo
        # ## Subtitulo
        # ### Otro subtitulo
        patron = re.compile(
            r"^\s{0,3}#{1,6}\s+(.+?)\s*$"
        )

        def guardar():
            texto = "\n".join(
                contenido_actual
            ).strip()

            if texto:
                secciones.append(
                    (
                        titulo_actual,
                        texto,
                    )
                )

        for linea in lineas:
            coincidencia = patron.match(linea)

            if coincidencia:
                guardar()

                titulo_actual = (
                    coincidencia.group(1).strip()
                )

                contenido_actual = [
                    linea
                ]

            else:
                contenido_actual.append(
                    linea
                )

        guardar()

        return secciones

    def _dividir_texto(
        self,
        texto: str,
    ) -> List[str]:
        """
        Divide texto largo intentando conservar párrafos completos.
        """
        if len(texto) <= self.MAX_CHUNK_CHARS:
            return [texto]

        # Separación correcta entre párrafos Markdown.
        parrafos = re.split(
            r"\n\s*\n",
            texto,
        )

        partes = []
        actual = ""

        for parrafo in parrafos:
            parrafo = parrafo.strip()

            if not parrafo:
                continue

            if not actual:
                actual = parrafo

            elif (
                len(actual)
                + len(parrafo)
                + 2
                <= self.MAX_CHUNK_CHARS
            ):
                actual += (
                    "\n\n"
                    + parrafo
                )

            else:
                partes.append(
                    actual
                )

                actual = parrafo

        if actual:
            partes.append(
                actual
            )

        return partes

    @staticmethod
    def _crear_fragmento(
        titulo: str,
        contenido: str,
        ruta: str,
    ) -> Dict[str, str]:
        return {
            "titulo": titulo,
            "contenido": contenido,
            "ruta": ruta,
        }

    def buscar(
        self,
        consulta: str,
    ) -> List[Dict[str, str]]:
        """
        Busca conocimiento relevante mediante coincidencia de palabras.

        La búsqueda:
        - elimina palabras comunes;
        - compara palabras completas;
        - da mayor peso a coincidencias en el título;
        - acepta frases exactas;
        - exige suficiente cobertura de la consulta para evitar
          falsos positivos.
        """
        consulta_normalizada = (
            self.normalizar_texto(
                consulta
            ).strip()
        )

        if not consulta_normalizada:
            return []

        palabras = self.extraer_palabras(
            consulta_normalizada
        )

        palabras = [
            palabra
            for palabra in palabras
            if palabra
            and palabra not in self.STOPWORDS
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

            palabras_titulo = set(
                self.extraer_palabras(
                    titulo
                )
            )

            palabras_contenido = set(
                self.extraer_palabras(
                    contenido
                )
            )

            coincidencias_titulo = sum(
                1
                for palabra in palabras
                if palabra in palabras_titulo
            )

            coincidencias_contenido = sum(
                1
                for palabra in palabras
                if palabra in palabras_contenido
            )

            coincidencias = (
                coincidencias_titulo
                + coincidencias_contenido
            )

            puntuacion = (
                coincidencias_titulo * 3
                + coincidencias_contenido
            )

            # Premio adicional si aparece la consulta completa.
            if consulta_normalizada in contenido:
                puntuacion += 5

            total_palabras = len(palabras)

            if total_palabras == 1:
                relevante = coincidencias >= 1

            elif total_palabras == 2:
                relevante = coincidencias >= 2

            else:
                porcentaje = (
                    coincidencias
                    / total_palabras
                )

                # Para consultas largas exigimos al menos
                # la mitad de las palabras relevantes.
                relevante = (
                    coincidencias >= 2
                    and porcentaje >= 0.50
                )

            if relevante:
                resultado = documento.copy()

                resultado["coincidencias"] = str(
                    coincidencias
                )

                resultado["puntuacion"] = str(
                    puntuacion
                )

                resultados.append(
                    resultado
                )

        resultados.sort(
            key=lambda documento: int(
                documento["puntuacion"]
            ),
            reverse=True,
        )

        return resultados

