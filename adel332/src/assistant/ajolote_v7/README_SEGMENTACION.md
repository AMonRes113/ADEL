# Ajolote Core V7 — segmentación funcional

Esta carpeta contiene una segmentación del archivo monolítico original.

Objetivo de esta primera fase: mantener la lógica interna y separar responsabilidades sin adaptar todavía a ADEL.

## Regla crítica
No modificar todavía dimensiones, seed, tokenización, embeddings, orden de inicialización, arquitectura de Brain/Router ni persistencia. Primero se valida equivalencia funcional.

## Ejecución
Desde el directorio padre:

```bash
python -m ajolote_v7_segmentado.main
```
