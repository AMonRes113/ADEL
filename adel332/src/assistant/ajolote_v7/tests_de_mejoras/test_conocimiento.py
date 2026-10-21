
from pathlib import Path

from ..knowledge.markdown import MarkdownKnowledge
from ..knowledge.buscador import BuscadorKnowledge
from ..knowledge.conocimiento import ConocimientoAjolote


# =========================
# 1. Rutas
# =========================

BASE_DIR = Path(__file__).resolve().parents[1]
VAULT_DIR = BASE_DIR / "knowledge" / "vault"


# =========================
# 2. Crear capas
# =========================

knowledge = MarkdownKnowledge(VAULT_DIR)

buscador = BuscadorKnowledge(knowledge)

conocimiento = ConocimientoAjolote(buscador)


# =========================
# 3. Consulta
# =========================

consulta = "¿Cómo calculo la corriente usando la ley de Ohm?"

resultado = conocimiento.consultar(
    consulta,
    top_k=3,
)


# =========================
# 4. Mostrar resultado
# =========================

print("Consulta:")
print(resultado["consulta"])

print("\nDocumentos encontrados:")

documentos = resultado["resultados"]

for documento in documentos:
    print(
        f"- {documento['titulo']} "
        f"| coincidencias: {documento['coincidencias']} "
        f"| puntuación: {documento['puntuacion']}"
    )


print("\nContexto construido:")
print(resultado["contexto"])

