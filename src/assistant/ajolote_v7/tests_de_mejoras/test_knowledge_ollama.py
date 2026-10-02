from pathlib import Path
import pytest
from ..knowledge.markdown import MarkdownKnowledge
from ..knowledge.buscador import BuscadorKnowledge
from ..knowledge.conocimiento import ConocimientoAjolote
from ..llm.ollama import GeneradorLocal
from ..config import cargar_config

BASE_DIR = Path(__file__).resolve().parents[1]
VAULT_DIR = BASE_DIR / "knowledge" / "vault"


def test_knowledge_retrieval_without_network():
    knowledge = MarkdownKnowledge(VAULT_DIR)
    resultado = ConocimientoAjolote(BuscadorKnowledge(knowledge)).consultar("ley de ohm", top_k=1)
    assert resultado["resultados"]
    assert resultado["contexto"]


def test_ollama_is_optional():
    config_path = Path(__file__).resolve().parents[4] / "config_ajolote_v7.json"
    config = cargar_config(str(config_path))
    ollama = GeneradorLocal(config)
    assert isinstance(ollama.disponible(forzar=True), bool)


if __name__ == "__main__":
    consulta = input("\nTú: ").strip()
    conocimiento = ConocimientoAjolote(BuscadorKnowledge(MarkdownKnowledge(VAULT_DIR)))
    resultado = conocimiento.consultar(consulta, top_k=1)
    print("Consulta:", resultado["consulta"])
    print("Documentos encontrados:", len(resultado["resultados"]))
    for documento in resultado["resultados"]:
        print(f"- {documento['titulo']} (puntuación: {documento['puntuacion']})")
    config_path = Path(__file__).resolve().parents[4] / "config_ajolote_v7.json"
    respuesta = GeneradorLocal(cargar_config(str(config_path))).generar([{"role":"user","content":f"{resultado['contexto']}\nPregunta: {consulta}"}])
    print("\nRespuesta de Ajolote:\n", respuesta or "Ollama no respondió.")
