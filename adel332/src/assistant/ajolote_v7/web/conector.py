from __future__ import annotations

import concurrent.futures
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional

from ..config import logger
from .cache import CacheTTL


class _ExtractorTexto(HTMLParser):
    """Parser HTML mínimo de la librería estándar: descarta
    <script>/<style>/<nav>/<footer> y va acumulando el texto visible
    de las demás etiquetas. No es tan preciso como trafilatura o
    BeautifulSoup, pero no añade dependencias externas."""

    ETIQUETAS_IGNORADAS = {
        "script",
        "style",
        "nav",
        "footer",
        "noscript",
        "svg",
    }

    def __init__(self):
        super().__init__()
        self._ignorando = 0
        self._piezas: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.ETIQUETAS_IGNORADAS:
            self._ignorando += 1

    def handle_endtag(self, tag):
        if (
            tag in self.ETIQUETAS_IGNORADAS
            and self._ignorando > 0
        ):
            self._ignorando -= 1

    def handle_data(self, data):
        if self._ignorando == 0:
            texto = data.strip()

            if texto:
                self._piezas.append(texto)

    def texto(self) -> str:
        return re.sub(
            r"\s+",
            " ",
            " ".join(self._piezas),
        ).strip()


def _extraer_texto_html(
    html: str,
    max_chars: int = 4000
) -> str:
    parser = _ExtractorTexto()

    try:
        parser.feed(html)
    except Exception:
        pass

    return parser.texto()[:max_chars]


class ConectorWeb:
    """Conector web de Ajolote.

    Permite realizar búsquedas web, leer feeds RSS/Atom,
    descargar páginas y extraer texto.

    No requiere una API key.
    """

    def __init__(
        self,
        cfg: Dict[str, Any]
    ):
        self.cfg = cfg

        web_cfg = cfg.get(
            "web",
            {}
        )

        self.cache = CacheTTL(
            web_cfg.get(
                "cache_ttl_seconds",
                300
            )
        )

    def _cfg(self):
        return self.cfg.get(
            "web",
            {}
        )

    def _headers(self):
        return {
            "User-Agent": self._cfg().get(
                "user_agent",
                "AjoloteCore/5.2"
            )
        }

    def _get(
        self,
        url: str
    ) -> Optional[str]:
        """Realiza una petición GET y devuelve el contenido."""

        web_cfg = self._cfg()

        if not web_cfg.get(
            "enabled",
            True
        ):
            return None

        try:
            req = urllib.request.Request(
                url,
                headers=self._headers(),
                method="GET"
            )

            with urllib.request.urlopen(
                req,
                timeout=web_cfg.get(
                    "timeout",
                    8
                )
            ) as resp:

                limite = web_cfg.get(
                    "max_bytes_pagina",
                    1_500_000
                )

                cuerpo = resp.read(
                    limite
                )

                charset = (
                    resp.headers.get_content_charset()
                    or "utf-8"
                )

                return cuerpo.decode(
                    charset,
                    errors="replace"
                )

        except Exception as exc:
            logger.debug(
                "ConectorWeb: fallo al pedir %s -> %s",
                url,
                exc
            )

            return None

    # --------------------------------------------------------
    # BÚSQUEDA WEB
    # --------------------------------------------------------

    def buscar_duckduckgo(
        self,
        consulta: str,
        k: Optional[int] = None
    ) -> List[Dict[str, str]]:
        """
        Busca información web mediante SearXNG.

        Se conserva el nombre del método para mantener
        compatibilidad con el resto de Ajolote.
        """

        k = k or self._cfg().get(
            "max_resultados_busqueda",
            5
        )

        clave_cache = (
            f"buscar::{consulta}::{k}"
        )

        cacheado = self.cache.get(
            clave_cache
        )

        if cacheado is not None:
            return cacheado

        # ----------------------------------------------------
        # Instancias públicas de respaldo
        # ----------------------------------------------------

        instancias = (
            "https://searx.tiekoetter.com/search",
            "https://search.pereira.is/search",
            "https://searxng.site/search",
        )

        for base_url in instancias:

            try:

                parametros = urllib.parse.urlencode(
                    {
                        "q": consulta,
                        "format": "json",
                        "language": "all",
                        "safesearch": 0,
                    }
                )

                url = (
                    f"{base_url}?{parametros}"
                )

                respuesta = self._get(
                    url
                )

                if not respuesta:
                    continue

                datos = json.loads(
                    respuesta
                )

                resultados = []

                for resultado in datos.get(
                    "results",
                    []
                ):

                    titulo = str(
                        resultado.get(
                            "title",
                            ""
                        )
                    ).strip()

                    href = str(
                        resultado.get(
                            "url",
                            ""
                        )
                    ).strip()

                    snippet = str(
                        resultado.get(
                            "content",
                            ""
                        )
                    ).strip()

                    if not titulo or not href:
                        continue

                    resultados.append(
                        {
                            "titulo": titulo,
                            "url": href,
                            "snippet": snippet,
                        }
                    )

                    if len(resultados) >= k:
                        break

                if resultados:

                    self.cache.set(
                        clave_cache,
                        resultados
                    )

                    return resultados

            except Exception as exc:

                logger.debug(
                    "SearXNG falló en %s: %s",
                    base_url,
                    exc
                )

                continue

        self.cache.set(
            clave_cache,
            []
        )

        return []

    # --------------------------------------------------------
    # FEEDS RSS / ATOM
    # --------------------------------------------------------

    def leer_feed(
        self,
        url: str,
        limite: int = 5
    ) -> List[Dict[str, str]]:

        clave_cache = (
            f"feed::{url}::{limite}"
        )

        cacheado = self.cache.get(
            clave_cache
        )

        if cacheado is not None:
            return cacheado

        crudo = self._get(
            url
        )

        if not crudo:
            return []

        try:
            root = ET.fromstring(
                crudo
            )

        except ET.ParseError as exc:

            logger.debug(
                "ConectorWeb: feed inválido %s -> %s",
                url,
                exc
            )

            return []

        items = []

        # RSS 2.0
        for item in root.findall(
            ".//item"
        )[:limite]:

            items.append(
                {
                    "titulo": (
                        item.findtext(
                            "title"
                        )
                        or ""
                    ).strip(),

                    "url": (
                        item.findtext(
                            "link"
                        )
                        or ""
                    ).strip(),

                    "fecha": (
                        item.findtext(
                            "pubDate"
                        )
                        or ""
                    ).strip(),
                }
            )

        # Atom
        if not items:

            ns = {
                "atom":
                "http://www.w3.org/2005/Atom"
            }

            for entry in root.findall(
                ".//atom:entry",
                ns
            )[:limite]:

                link_el = entry.find(
                    "atom:link",
                    ns
                )

                items.append(
                    {
                        "titulo": (
                            entry.findtext(
                                "atom:title",
                                default="",
                                namespaces=ns
                            )
                            or ""
                        ).strip(),

                        "url": (
                            link_el.get(
                                "href"
                            )
                            if link_el is not None
                            else ""
                        ),

                        "fecha": (
                            entry.findtext(
                                "atom:updated",
                                default="",
                                namespaces=ns
                            )
                            or ""
                        ).strip(),
                    }
                )

        self.cache.set(
            clave_cache,
            items
        )

        return items

    # --------------------------------------------------------
    # PÁGINA ESPECÍFICA
    # --------------------------------------------------------

    def fetch_texto(
        self,
        url: str,
        max_chars: int = 4000
    ) -> Optional[str]:

        clave_cache = (
            f"pagina::{url}::{max_chars}"
        )

        cacheado = self.cache.get(
            clave_cache
        )

        if cacheado is not None:
            return cacheado

        html = self._get(
            url
        )

        if not html:
            return None

        texto = _extraer_texto_html(
            html,
            max_chars
        )

        self.cache.set(
            clave_cache,
            texto
        )

        return texto

    # --------------------------------------------------------
    # CONCURRENCIA
    # --------------------------------------------------------

    def fetch_muchos(
        self,
        urls: List[str],
        max_chars: int = 2000,
        max_workers: int = 6
    ) -> Dict[str, Optional[str]]:
        """Descarga varias URLs en paralelo."""

        resultados: Dict[
            str,
            Optional[str]
        ] = {}

        if not urls:
            return resultados

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=max_workers
        ) as pool:

            futuros = {
                pool.submit(
                    self.fetch_texto,
                    u,
                    max_chars
                ): u
                for u in urls
            }

            for futuro in concurrent.futures.as_completed(
                futuros
            ):

                u = futuros[futuro]

                try:
                    resultados[u] = (
                        futuro.result()
                    )

                except Exception as exc:

                    logger.debug(
                        "ConectorWeb: fallo en "
                        "fetch_muchos para %s -> %s",
                        u,
                        exc
                    )

                    resultados[u] = None

        return resultados