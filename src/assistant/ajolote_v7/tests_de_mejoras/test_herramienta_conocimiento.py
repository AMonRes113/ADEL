
from pathlib import Path

from ..knowledge.herramienta import HerramientaConocimiento


# =========================
# 1. Ruta del vault
# =========================

BASE_DIR = Path(__file__).resolve().parents[1]
VAULT_DIR = BASE_DIR / "knowledge" / "vault"


# =========================
# 2. Crear herramienta
# =========================

herramienta = HerramientaConocimiento(VAULT_DIR)


# =========================
# 3. Ejecutar consulta
# =========================

consulta = "¿Cómo calculo la corriente usando la ley de Ohm?"

resultado = herramienta.ejecutar(
    consulta,
    top_k=3,
)


# =========================
# 4. Mostrar resultado
# =========================

print("Consulta:")
print(resultado["consulta"])

print("\nDocumentos recuperados:")

for documento in resultado["resultados"]:
    print(
        f"- {documento['titulo']} "
        f"| coincidencias: {documento['coincidencias']} "
        f"| puntuación: {documento['puntuacion']}"
    )

print("\nContexto:")
print(resultado["contexto"])

