from __future__ import annotations

import json
import time

from ..core.ajolote_core import AjoloteCore

def chat_terminal(cerebro: AjoloteCore):

    nombre = cerebro.cfg.get("assistant_name", "Ajolote")

    print(f"\n{nombre} Core V{cerebro.VERSION}")
    print("Escribe /ayuda para ver comandos. /salir para terminar.\n")

    while True:

        try:
            entrada = input("Tú > ").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{nombre} > Hasta luego.")
            break

        if not entrada:
            continue

        cmd = entrada.lower()

        if cmd == "/salir":
            cerebro.guardar()
            print(f"{nombre} > Estado guardado. Hasta luego.")
            break

        if cmd == "/ayuda":
            print(f"""
Comandos:
  /ayuda        muestra esta ayuda
  /estado       estado del cerebro
  /rendimiento  métricas rápidas de rendimiento y cachés
  /memoria      últimos recuerdos guardados
  /historial    turnos de la conversación actual
  /conceptos    conceptos semánticos
  /guardar      guarda el modelo y memorias
  /checkpoint   crea un checkpoint
  /consolidar   fusiona recuerdos similares
  /ollama       comprueba el generador local (chequeo real, no cacheado)
  /web <texto>  busca en la web directamente (sin pasar por el LLM)
  /feed <url>   lee un RSS/Atom directamente
  /aprender <texto> | <respuesta>   guarda una asociación explícita
  /limpiar      limpia memoria de trabajo y el historial de conversación
  /salir        guarda y termina
""")
            continue

        if cmd == "/estado":
            print(json.dumps(cerebro.estado(), indent=2, ensure_ascii=False))
            continue

        if cmd == "/rendimiento":
            print(json.dumps({"version": cerebro.VERSION, "cache_matematica": len(cerebro.math_cache.data), "cache_respuestas": len(cerebro.respuesta_cache.data), "memorias": len(cerebro.memoria_episodica.memories), "ollama_cacheado": cerebro.generador._ultimo_estado}, indent=2, ensure_ascii=False))
            continue

        if cmd == "/memoria":
            for m in cerebro.memoria_episodica.memories[-10:]:
                print("-", m.get("entrada"), "=>", m.get("respuesta"))
            continue

        if cmd == "/historial":
            for turno in cerebro.conversacion.mensajes():
                print(f"[{turno['role']}] {turno['content']}")
            continue

        if cmd == "/conceptos":
            for concepto_nombre, data in cerebro.memoria_semantica.nodes.items():
                print("-", concepto_nombre, ":", data.get("datos"))
            continue

        if cmd == "/guardar":
            cerebro.guardar()
            print(f"{nombre} > Guardado.")
            continue

        if cmd == "/checkpoint":
            ruta = cerebro.checkpoint()
            print(f"{nombre} > Checkpoint creado en {ruta}")
            continue

        if cmd == "/consolidar":
            print(f"{nombre} > Recuerdos fusionados:", cerebro.consolidar_memoria())
            continue

        if cmd == "/ollama":
            disponible = cerebro.generador.disponible(forzar=True)
            print(f"{nombre} > Ollama:", "disponible" if disponible else "no disponible")
            continue

        if cmd.startswith("/aprender "):
            dato = entrada[len("/aprender "):].strip()
            if "|" not in dato:
                print(f"{nombre} > Usa: /aprender pregunta | respuesta")
            else:
                pregunta, respuesta = [x.strip() for x in dato.split("|", 1)]
                cerebro.memoria_conversacional.registrar_turno(pregunta, respuesta, "memoria", 2.0)
                cerebro.guardar()
                print(f"{nombre} > Aprendido y guardado.")
            continue

        if cmd == "/limpiar":
            cerebro.memoria_trabajo.items = []
            cerebro.conversacion.limpiar()
            print(f"{nombre} > Memoria de trabajo e historial limpiados.")
            continue

        if cmd.startswith("/web "):
            consulta = entrada[len("/web "):].strip()
            inicio = time.time()
            resultados = cerebro.web.buscar_duckduckgo(consulta)
            duracion = time.time() - inicio
            print(f"{nombre} > {len(resultados)} resultados en {duracion:.2f}s:")
            for r in resultados:
                print(f"  - {r['titulo']} ({r['url']})")
                print(f"    {r['snippet']}")
            continue

        if cmd.startswith("/feed "):
            url_feed = entrada[len("/feed "):].strip()
            inicio = time.time()
            items = cerebro.web.leer_feed(url_feed)
            duracion = time.time() - inicio
            print(f"{nombre} > {len(items)} entradas en {duracion:.2f}s:")
            for it in items:
                print(f"  - [{it['fecha']}] {it['titulo']} ({it['url']})")
            continue

        # Streaming real: se imprime cada fragmento apenas llega.
        print(f"{nombre} > ", end="", flush=True)

        recibido_algo = False
        for fragmento in cerebro.conversar_stream(entrada):
            print(fragmento, end="", flush=True)
            recibido_algo = True

        if not recibido_algo:
            print("(sin respuesta)")

        print()

