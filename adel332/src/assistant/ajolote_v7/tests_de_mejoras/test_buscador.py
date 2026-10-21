
from pathlib import Path

from ..knowledge.markdown import MarkdownKnowledge
from ..knowledge.buscador import BuscadorKnowledge


# =========================
# 1. Rutas
# =========================

BASE_DIR = Path(__file__).resolve().parents[1]
VAULT_DIR = BASE_DIR / "knowledge" / "vault"


# =========================
# 2. Cargar conocimiento
# =========================

knowledge = MarkdownKnowledge(VAULT_DIR)


# =========================
# 3. Crear buscador
# =========================

buscador = BuscadorKnowledge(knowledge)


# =========================
# 4. Realizar búsqueda
# =========================

consulta = "¿Cómo calculo la corriente usando la ley de Ohm?"

resultados = buscador.buscar(
    consulta,
    top_k=3,
)


# =========================
# 5. Mostrar resultados
# =========================

print("Consulta:", consulta)
print("Resultados:", len(resultados))

for posicion, documento in enumerate(resultados, start=1):
    print(
        f"{posicion}. {documento['titulo']} "
        f"| coincidencias: {documento['coincidencias']} "
        f"| puntuación: {documento['puntuacion']}"
    )

