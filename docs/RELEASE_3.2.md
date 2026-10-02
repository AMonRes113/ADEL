# ADEL 3.2 — Release notes

## Objetivo

La 3.2 corrige la interacción real del laboratorio y agrega Proto-bro sin romper el solver, Ajolote V7 ni los proyectos existentes.

## Web

- Cableado interactivo reconstruido con terminales y rutas SVG reales.
- Arrastre de componentes estable y sin reconstrucción por píxel.
- Nombres de componentes en una etiqueta independiente del dibujo, con truncado seguro.
- Representaciones SVG específicas para resistencias, baterías, capacitores, inductores, diodos, LED, interruptores, potenciómetros, motores, transistores, op-amps y compuertas.
- Catálogo de 32 tipos de componentes.
- Nuevo modo Proto-bro.

## Ajolote

- ADEL 3.2 no usa Gemini ni otro proveedor de IA.
- La única generación conversacional es mediante Ollama local.
- Se consulta `/api/tags` para detectar modelos instalados.
- Se selecciona automáticamente un modelo disponible, priorizando la configuración y después modelos locales conocidos.
- La interfaz muestra el estado de Ollama y permite seleccionar un modelo instalado.
- Se corrigió la normalización de la respuesta de Ajolote para que la UI reciba texto y no el objeto interno del core.
- Se envía `num_ctx` al payload de Ollama.

## Proto-bro

- Protoboard virtual con 30 columnas y dos bancos de cinco agujeros.
- Rieles de alimentación y tierra.
- Jumpers persistentes.
- Colocación y eliminación de componentes entre agujeros.
- Estado guardado dentro del proyecto `.adel`.
- Preparado para una futura capa de sincronización con hardware físico.

## Compatibilidad y seguridad

- `WorkspaceState` pasa a versión 3.2.
- `ProjectStore` migra de forma conservadora y crea un Proto-bro vacío cuando abre un proyecto anterior.
- Se validan terminales antes de aceptar conexiones.
- Conexiones duplicadas se detectan incluso si se intentan en orden inverso.
- Los componentes sin modelo físico no producen resultados numéricos inventados.

## Verificación

- 34 tests automatizados pasan.
- Prueba de catálogo: creación y eliminación de los 32 tipos.
- Prueba E2E de API: crear → mover → renombrar → conectar → simular → borrar cable → resetear.
- Circuito de referencia: 12 V + 100 Ω → 0.12 A y 1.44 W.
- Persistencia y recuperación de Proto-bro verificadas.
- Integración Ollama verificada mediante servidor local simulado: detección de modelos, selección automática y generación NDJSON.
- JavaScript validado con `node --check`.

La automatización de Chromium sobre `127.0.0.1` está bloqueada por la política del entorno de construcción (`ERR_BLOCKED_BY_ADMINISTRATOR`), por lo que la validación visual final debe hacerse en el navegador local del usuario.
