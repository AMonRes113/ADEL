from .core.ajolote_core import AjoloteCore
from .terminal.chat import chat_terminal


if __name__ == "__main__":
    cerebro = AjoloteCore()

    if not cerebro.memoria_episodica.memories:
        frases = [
            ("hola", "Hola, soy Ajolote Core. Estoy listo para ayudarte.", "lenguaje"),
            ("quien eres", "Soy Ajolote Core, un sistema local con memoria, herramientas y aprendizaje experimental.", "lenguaje"),
            ("qué puedes hacer", "Puedo conversar, recordar experiencias, aprender asociaciones y usar herramientas.", "lenguaje"),
        ]

        for entrada, salida, tarea in frases:
            cerebro.aprender(entrada, salida, tarea=tarea, importancia=1.2)

        cerebro.aprender_concepto("Ajolote Core", {"tipo": "IA local híbrida", "version": cerebro.VERSION})
        cerebro.aprender_concepto("Ley de Ohm", {"formula": "V = I * R", "categoria": "electricidad"})
        cerebro.relacionar("Ley de Ohm", "pertenece_a", "electricidad")
        cerebro.relacionar("Ajolote Core", "tiene", "memoria episódica")

        cerebro.guardar()

    chat_terminal(cerebro)
