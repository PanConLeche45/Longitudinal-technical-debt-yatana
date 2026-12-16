# Demostración de las correcciones: Sprint 2 vs Sprint 3 sobre datos reales

**Piloto:** commons-lang · **Corte:** `rel/commons-lang-3.20.0` ·
`decision_sha = 598dfc163b8b410fb3bb8794521206ec8dcec82a` · `decision_time = 2025-11-12T19:55:59+00:00`
**Umbral de commit masivo:** 50 · **k:** 2 · **Artefactos focales:** 30 (los del registro de identidad de E2 para ese corte)

El objetivo de esta comparación es mostrar que las correcciones del Sprint 3 **no alteran los
resultados del piloto salvo donde debían alterarlos**, y que el único cambio está corroborado por
la otra familia de evidencia.

## Procedimiento

1. Clon limpio de `https://github.com/apache/commons-lang.git`.
2. Extracción en **modo contrato**, consumiendo `E2_REGISTRO_IDENTIDAD.csv` de E2 filtrado a ese
   `decision_sha` (30 filas), en lugar del CSV `artifact_id,path` del Sprint 2.
3. Comparación por ruta, campo a campo, contra
   `sprint2_E3/out/commons-lang/E3_COCHANGE_FEATURES_commons-lang_2025-11-12_mf50.csv`.

Comparables: 30 de 30. Commits usados: **4,418** en ambos sprints (16 masivos excluidos).

## Resultado

| | |
|---|---|
| Artefactos con medidas **idénticas** | **29 de 30** |
| Artefactos con alguna diferencia | **1** |

### El único cambio

`src/main/java/org/apache/commons/lang3/ClassUtils.java`

| Campo | Sprint 2 | Sprint 3 |
|---|---|---|
| `n_commits_e3` | 193 | **191** |
| `max_conf_k2` (M2) | 0.1606 | **0.1623** |
| `ccd_k2` (M1) | sin cambio | sin cambio |
| `n_commits_episodio_previo_no_contados` | — | **2** |

**Por qué cambió.** Es el único artefacto del corte que E2 declara como reintroducción:
`episode_id = ...ClassUtils.java#ep2`, `identity_status = indeterminado_reintroduccion`. La
decisión de diseño **D7** del Sprint 3 detiene el recorrido en la última alta del archivo, así que
los 2 commits de su episodio anterior dejan de contarse. M2 sube porque su denominador
(`n_commits_e3`) baja mientras el numerador del socio principal no cambia.

**Lo que esto demuestra.** La corrección es exactamente tan amplia como debía ser: toca el único
artefacto con el defecto y ninguno más. Y no se apoya en el criterio de E3 sobre su propia
identidad: el artefacto fue señalado como reintroducción por **E2**, de forma independiente, y el
`episode_check` del manifiesto confirma que E3 deriva el mismo número de episodio desde las altas
observadas en la historia del corte (**0 discrepancias en los 30 artefactos**).

## Integración del mismo corte bajo la clave del contrato

```
keys_e2 = 30 · keys_e3 = 30 · filas integradas = 30
issues = [] · filas descartadas por pertenecer a otro corte = 0
evidence_status: observado 29 · no_verificable 1 (ClassUtils#ep2)
flagged_lineage = []
```

El `flagged_lineage` vacío merece una nota: el contraste entre `prior_commits` de E2 y
`n_commits_e3 + n_commits_excluded_large` de E3 ya no marca ningún caso en los 30 artefactos.
En el Sprint 2 ese contraste comparaba un historial con frontera de episodio (E2) contra uno sin
ella (E3); desde el Sprint 3 ambas familias acotan la historia al mismo episodio y coinciden.

`no_verificable` en ClassUtils no es un problema de medición: la medida está calculada
correctamente sobre su episodio vigente, pero la identidad del artefacto a través de la
reintroducción no está sustentada, y así queda etiquetado en lugar de pasar como observación firme.

## Archivos de esta carpeta

| Archivo | Qué es |
|---|---|
| `E2_REGISTRO_IDENTIDAD_entrada_T5.csv` | La entrada exacta de E2 que se consumió (30 filas del corte) |
| `E3_COCHANGE_FEATURES_*.csv` | Medidas por artefacto bajo la clave del contrato |
| `E3_COCHANGE_PAIRS_*.csv` | Pares dirigidos con su confianza |
| `E3_COMMITS_USED_*.csv` | Los 4,418 commits usados y los 16 masivos excluidos |
| `E3_RUN_MANIFEST_*.json` | Procedencia, parámetros y las tres verificaciones (temporal, ancestría, episodios) |
| `INTEGRATED_E1_E2_E3_*.csv` | Tabla integrada E1+E2+E3 del corte |
| `INTEGRATION_CHECKS_*.json` | Incidencias, descartes por corte ajeno y resumen de `evidence_status` |

## Reproducir

```bash
git clone https://github.com/apache/commons-lang.git repos/commons-lang

python3 sprint2_E3/scripts/extract_cochange.py \
  --repo repos/commons-lang --project commons-lang \
  --decision-ref rel/commons-lang-3.20.0 \
  --registry out_sprint3_e3/commons-lang/E2_REGISTRO_IDENTIDAD_entrada_T5.csv \
  --out out_sprint3_e3/commons-lang
```
