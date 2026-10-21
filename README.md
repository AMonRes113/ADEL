# ADEL 3.3

**Asistente para el Desarrollo Electrónico y Lógico** — laboratorio electrónico local-first.

## Qué incluye

- WorkspaceState compatible con el formato de proyecto ADEL.
- Editor visual de circuitos con movimiento por pointer events.
- Representaciones SVG de componentes con nombres independientes del tamaño gráfico.
- Cableado interactivo con rutas ortogonales, creación, selección y borrado.
- Cableado entre terminales y eliminación de cables.
- Solver MNA real para resistencias, baterías, fuentes DC y motor DC modelado resistivamente.
- Diagnósticos físicos estructurados.
- Run IDs, mediciones y experimentos.
- Proyectos `.adel` persistentes.
- Ajolote V7 contextual usando exclusivamente Ollama local.
- Selector automático del modelo Ollama instalado y estado visible de Ollama.
- Proto-bro: protoboard virtual persistente con agujeros, jumpers y colocación de componentes.
- Router/clasificador neuronal con gate de confianza.
- Catálogo extensible de más de 30 componentes.
- Componentes futuros ya disponibles en la UI y persistencia, marcados como `modelo pendiente` hasta que exista su física.
- WebSocket para sincronización del workspace.
- Health check y batería automatizada.
- Formato de proyecto 3.3 con migración conservadora desde 3.2 y versiones anteriores.

## Arranque en Windows / PowerShell

Desde la carpeta que contiene `src`, `tests` y `requirements.txt`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m pytest -q
python -m uvicorn src.backend.api:app --reload
```

Abre:

- `http://127.0.0.1:8000`
- `http://127.0.0.1:8000/docs`

## Primer circuito

En la interfaz puedes pulsar **Crear circuito de prueba**. ADEL crea:

```text
B1 = 12 V
R1 = 100 Ω
```

con las conexiones necesarias. Pulsa **Simular** y el solver debe obtener:

```text
R1: I = 0.12 A
R1: P = 1.44 W
```

## Componentes

La UI incluye fuentes, pasivos, semiconductores, control, analógico, digital, actuadores e instrumentos. Los componentes sin modelo físico aparecen como `modelo pendiente`; pueden colocarse, mover, cablear, guardar y duplicar sin fingir resultados de simulación.

## Arquitectura

```text
Browser
  ↓ REST / WebSocket
FastAPI
  ↓
ADELService
  ├── WorkspaceState
  ├── ProjectStore
  ├── Experiments
  ├── Measurements
  ├── Ajolote
  └── NetlistSolver / MNA
```

El objetivo es que futuras implementaciones de capacitores, inductores, diodos, transistores y lógica digital reutilicen el mismo `ComponentModel`, `WorkspaceState`, conexiones y UI, agregando únicamente sus modelos físicos/digitales.

## Comprobación actual

La versión 3.3 pasa 34 pruebas automatizadas y pruebas E2E del API.
