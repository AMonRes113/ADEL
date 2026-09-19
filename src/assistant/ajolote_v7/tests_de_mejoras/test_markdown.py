from pathlib import Path

from ..knowledge.markdown import MarkdownKnowledge


BASE_DIR = Path(__file__).resolve().parents[1]
VAULT_DIR = BASE_DIR / "knowledge" / "vault"

knowledge = MarkdownKnowledge(VAULT_DIR)

print("Vault:", VAULT_DIR)
print("Documentos encontrados:", len(knowledge.cargar_documentos()))

resultados = knowledge.buscar("¿Cómo calculo la corriente usando la ley de Ohm?")

print("Resultados de búsqueda:", len(resultados))

for documento in resultados:
    print("\n---")
    print("Título:", documento["titulo"])
    print("Coincidencias:", documento["coincidencias"])
    print("Ruta:", documento["ruta"])
    print("Contenido:")
    print(documento["contenido"])