# ADEL 3.1 — Release notes

## Objetivo

La 3.1 corrige la integración web de 3.0 y deja una base estable para las siguientes iteraciones sin cambiar el contrato del `WorkspaceState`/formato `.adel` 3.0.

## Correcciones principales

- Los assets web (`app.js` y `style.css`) ahora se sirven realmente desde `/static`.
- El editor usa pointer events y actualiza la posición del componente sin reconstruir todo el DOM durante el arrastre.
- Los cables se dibujan desde las posiciones reales de los terminales.
- Se puede crear, seleccionar, mover, duplicar y eliminar componentes.
- Se puede crear y eliminar cableado.
- `Delete` elimina el componente seleccionado.
- `Escape` cancela una conexión en progreso.
- Guardar, abrir, nuevo laboratorio, renombrar proyecto, simular y experimentar tienen rutas funcionales.
- Se añadió búsqueda del catálogo.
- Se añadió zoom de canvas y modo foco.
- El catálogo contiene 32 componentes.
- Los componentes aún sin modelo físico se marcan como `modelo pendiente` y no generan resultados falsos.
- Se corrigió el cambio de nombre de componentes para que actualice `ComponentModel.name` y no una propiedad fantasma.

## Compatibilidad

La estructura persistente sigue usando `WorkspaceState`/formato `.adel` 3.0. Esto es intencional: 3.1 es una evolución compatible de la plataforma, no una migración destructiva.

## Verificación

- 28 tests automatizados pasan.
- E2E de API verificado: crear → mover → renombrar → conectar → simular → borrar cable → resetear.
- Verificación de assets HTTP: HTML, CSS y JS servidos correctamente.
- Circuito de referencia: 12 V + 100 Ω → 0.12 A, 1.44 W.

## Componentes disponibles

Fuentes, pasivos, semiconductores, control, analógico, digital, actuadores, conexiones e instrumentos. La arquitectura de catálogo permite añadir modelos físicos sin cambiar la representación visual/persistente de los componentes.
