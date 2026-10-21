from __future__ import annotations

from pathlib import Path

import pymupdf4llm


class PDFImporter:
    """Convierte archivos PDF a Markdown para la base de conocimiento de Ajolote."""

    def __init__(
        self,
        inbox_path: str | Path,
        vault_path: str | Path,
    ):
        self.inbox_path = Path(inbox_path)
        self.vault_path = Path(vault_path)

    def importar(
        self,
        pdf_path: str | Path,
        carpeta: str | None = None,
    ) -> Path:
        """
        Convierte un PDF a Markdown.

        El PDF original no se modifica.
        El Markdown generado se guarda dentro del vault.
        """

        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            raise FileNotFoundError(
                f"No se encontró el PDF: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                "El archivo proporcionado no es un PDF."
            )

        if carpeta:
            destino = self.vault_path / carpeta
        else:
            destino = self.vault_path

        destino.mkdir(
            parents=True,
            exist_ok=True,
        )

        nombre_markdown = pdf_path.stem + ".md"
        salida = destino / nombre_markdown

        markdown = pymupdf4llm.to_markdown(
            str(pdf_path)
        )

        salida.write_text(
            markdown,
            encoding="utf-8",
        )

        return salida

    def importar_todos(
        self,
        carpeta: str | None = None,
    ) -> list[Path]:
        """Convierte todos los PDF encontrados en inbox."""

        if not self.inbox_path.exists():
            return []

        archivos_pdf = sorted(
            self.inbox_path.glob("*.pdf")
        )

        resultados = []

        for pdf in archivos_pdf:
            try:
                salida = self.importar(
                    pdf,
                    carpeta=carpeta,
                )

                resultados.append(salida)

            except Exception as exc:
                print(
                    f"No se pudo importar "
                    f"{pdf.name}: {exc}"
                )

        return resultados