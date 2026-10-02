# ADEL 3.3 — Release notes

## Qué cambia

- Paleta completa de 32 tipos con representación SVG diferenciada y terminales coherentes.
- Inspector persistente: propiedades, modelo físico, último RUN, historial de cambios y deshacer.
- Flujo de corriente: cables animados según magnitud/dirección calculada por el solver.
- Solver DC ampliado: resistencias, motor DC, fuentes, interruptores/pulsador, capacitor en DC, inductor en DC y modelos educativos por tramos para diodo/LED/Zener.
- Diagnósticos explícitos: ADEL no inventa mediciones para componentes sin modelo.
- Proto-bro reconstruido con bancos A–E/F–J, 30 columnas, canal central, rieles, jumpers persistentes, piezas de 2/3/múltiples terminales, selección y topología de nodos.
- Compatibilidad con coordenadas Proto-bro de ADEL 3.2.
- Interfaz clara gris/blanco con rojo como color de acción, flujo y diagnóstico.
- Ajolote sigue siendo local mediante Ollama; el estado real del workspace se inyecta en la consulta.

## Validación

- `PYTHONPATH=. pytest -q` → 34 passed.
- API E2E: 32 tipos, creación/eliminación, cableado, simulación MNA, flujo, historial/deshacer y Proto-bro 2/3 terminales.
- Caso base: 12 V / 100 Ω → 0.12 A.
- Interruptor abierto/cerrado verificado.
- Persistencia `.adel` y migración 3.2 → 3.3 verificada.
- JavaScript validado con `node --check`.

## Nota de física

Las representaciones visuales pueden ser fieles a la forma y terminales del componente sin implicar que todos tengan todavía un modelo temporal completo. ADEL marca esta diferencia explícitamente para evitar resultados falsos.
