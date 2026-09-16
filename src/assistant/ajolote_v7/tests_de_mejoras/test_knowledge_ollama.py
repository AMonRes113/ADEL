
from pathlib import Path

from ..knowledge.markdown import MarkdownKnowledge
from ..knowledge.buscador import BuscadorKnowledge
from ..knowledge.conocimiento import ConocimientoAjolote
from ..llm.ollama import GeneradorLocal
from ..config import cargar_config


# =========================
# 1. Rutas
# =========================

BASE_DIR = Path(__file__).resolve().parents[1]
VAULT_DIR = BASE_DIR / "knowledge" / "vault"


# =========================
# 2. Crear sistema de conocimiento
# =========================

knowledge = MarkdownKnowledge(VAULT_DIR)

buscador = BuscadorKnowledge(knowledge)

conocimiento = ConocimientoAjolote(buscador)


# =========================
# 3. Consulta
# =========================

consulta = input("\nTú: ").strip()

resultado = conocimiento.consultar(
    consulta,
    top_k=1,
)


# =========================
# 4. Mostrar recuperación
# =========================

print("Consulta:", resultado["consulta"])

documentos = resultado["resultados"]

print("Documentos encontrados:", len(documentos))

for documento in documentos:
    print(
        f"- {documento['titulo']} "
        f"(coincidencias: {documento['coincidencias']}, "
        f"puntuación: {documento['puntuacion']})"
    )


# =========================
# 5. Obtener contexto
# =========================

contexto = resultado["contexto"]


# =========================
# 6. Cargar configuración
# =========================

config = cargar_config()


# =========================
# 7. Preparar Ollama
# =========================

ollama = GeneradorLocal(config)


# =========================
# 8. Crear mensajes
# =========================

mensajes = [
    {
        "role": "system",
        "content": (
            "Eres Ajolote, un asistente educativo. "
            "Responde en español de forma clara y breve. "
            "Usa únicamente el conocimiento proporcionado "
            "como fuente principal para responder. "
            "No inventes información que no esté respaldada "
            "por el contexto."
        ),
    },
    {
        "role": "user",
        "content": (
            f"Estos son los documentos relevantes encontrados "
            f"en la base de conocimiento:\n\n"
            f"---\n"
            f"{contexto}\n"
            f"---\n\n"
            f"Pregunta: {consulta}"
        ),
    },
]


# =========================
# 9. Consultar Ollama
# =========================

respuesta = ollama.generar(mensajes)


# =========================
# 10. Mostrar respuesta
# =========================

print("\nRespuesta de Ajolote:")

if respuesta:
    print(respuesta)
else:
    print("Ollama no respondió.")

