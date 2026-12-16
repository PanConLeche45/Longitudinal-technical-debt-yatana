# Medidas candidatas E3 (máximo dos) — nivel archivo

Ambas salen de la **misma tabla de pares** del extractor: commits ancestros del decision commit,
no-merge, con ≤ 50 archivos de producción. Parámetros fijados **antes** de ver resultados.

**Notación** (archivo *f*, momento *t*):
- `n_t(f)` = commits elegibles hasta *t* que tocan *f* (`n_commits_e3`)
- `cc_t(f,g)` = commits elegibles hasta *t* que tocan *f* **y** *g* (`cochange_count`)

---

## M1 — Grado de co-change (`ccd_k2`)

| | |
|---|---|
| **Fórmula** | `M1_t(f) = | { g ≠ f : cc_t(f,g) ≥ 2 } |` |
| **Qué representa** | **Anchura** del acoplamiento lógico: con cuántos archivos distintos cambia *f* de forma repetida. Equivale a NOCC(f, n = 2) de D'Ambros, Lanza & Robbes (2009). Alto = cambiar *f* tiende a arrastrar a muchos otros (*shotgun surgery*). |

## M2 — Confianza máxima de acoplamiento (`max_conf_k2`)

| | |
|---|---|
| **Fórmula** | `M2_t(f) = max_{g : cc_t(f,g) ≥ 2} cc_t(f,g) / n_t(f)` (0 si ningún par llega a 2) |
| **Qué representa** | **Fuerza** de la dependencia más intensa: "cuando *f* cambia, ¿en qué proporción cambia también su socio principal?". Es la *confidence* de la regla f ⇒ g (Zimmermann et al., 2005). Normalizada por la actividad de *f*. |

---

## Ejemplo manual 1 — C028 `queue/SynchronizedQueue.java` (commons-collections, t = 2025-04-19, snapshot CIMPS)

```bash
git log --no-merges --format='%h %cs %s' 7f7fb0244 -- src/main/java/org/apache/commons/collections4/queue/SynchronizedQueue.java
git show --name-only --format= <SHA> -- src/main/java | grep -c '\.java$'
```

| Commit | Fecha | Mensaje | Arch. prod. | ¿Elegible? | Otros archivos |
|---|---|---|---|---|---|
| ~~8ee475dcc~~ | 2025-05-20 | Update Apache License URL to HTTPS | 359 | **no: es FUTURO** respecto de 4.5.0 (no es ancestro de `7f7fb0244`) | — |
| 3a5c5c283 | 2022-11-06 | (chore) Fix minor typos | 57 | **no** (masivo) | — |
| 1e0646ee8 | 2022-05-31 | Remove noisy inline comments | 28 | sí | MapUtils, MultiMapUtils, PredicateUtils, SetUniqueList, AbstractMultiValuedMapDecorator, ListOrderedSet, + 21 más |
| a6d53a764 | 2020-03-30 | Standardize on American English spelling of 'behavior' | 46 | sí | **QueueUtils**, MapUtils, MultiMapUtils, PredicateUtils, SetUniqueList, AbstractMultiValuedMapDecorator, ListOrderedSet, + 38 más |
| b0b5759d5 | 2019-05-10 | Close tags in class-level Javadoc | 181 | **no** (masivo) | — |
| 9f1dabed5 | 2018-07-07 | Remove redundant type arguments | 1 | sí | (ninguno) |
| c6dc370ab | 2018-01-02 | [COLLECTIONS-575] Synchronized queue wrapper in QueueUtils | 2 | sí | **QueueUtils** |

- `n(f) = 4` elegibles (+ 2 masivos excluidos = 6 = `prior_commits` de mi E2 en 2025-04-19 ✔)
- En 2025-11-12 se agrega el barrido de licencia: masivos = 3, `prior_commits` = 7, y M1/M2 **no cambian** (el masivo se excluye)
- Socios con `cc ≥ 2`: QueueUtils, MapUtils, MultiMapUtils, PredicateUtils, SetUniqueList,
  AbstractMultiValuedMapDecorator, ListOrderedSet → **M1 = 7**
- Máximo `cc` = 2 → **M2 = 2 / 4 = 0.50**

**Script** (`out/commons-collections/E3_COCHANGE_FEATURES_commons-collections_2025-04-19_mf50.csv`,
fila C028): `n_commits_e3 = 4, n_commits_excluded_large = 2, ccd_k2 = 7, max_conf_k2 = 0.5` → **coincide**.

**Lectura crítica:** de los 7 socios, **sólo QueueUtils** tiene relación de diseño (COLLECTIONS-575);
los otros 6 vienen de dos barridos cosméticos (comentarios y ortografía). Es el ejemplo más claro de
la limitación H-05.

## Ejemplo manual 2 — F026 `DoubleRange.java` (commons-lang, t = 2025-11-12)

| Commit | Fecha | Mensaje | ¿Elegible? | Otros archivos |
|---|---|---|---|---|
| d8f7c3843 | 2025-09-16 | Add DoubleRange.fit(double) | sí | (ninguno) |
| a82f4cb50 | 2025-05-20 | Update Apache License URL to HTTPS | **no** (254 arch.) | — |
| a1e911a93 | 2022-10-23 | Fix simple broken javadoc | sí | ClassUtils, IntegerRange, LongRange |
| 57ddce119 | 2022-10-17 | Add NumberRange, DoubleRange, IntegerRange, LongRange | sí | IntegerRange, LongRange, NumberRange, Range, time/DurationUtils |

`n = 3` → IntegerRange 2, LongRange 2, resto 1 → **M1 = 2**, **M2 = 2/3 = 0.667**. Script, fila F026:
igual. Aquí los dos socios **sí** son de diseño (familia de rangos creada junta).

---

## Especificación de cálculo (Sprint 3, contrato de datos v1.0)

Punto B2 del Sprint 3: dejar por escrito, sin ambigüedad, de qué está hecha cada medida.
Todo lo de esta sección está implementado en `scripts/extract_cochange.py` y verificado por
`scripts/test_sprint3_e3.py` (19/19, 7 negativas).

| Elemento | Decisión | Dónde |
|---|---|---|
| **Umbral de repetición k** | `k = 2`. Un par visto **una sola vez** se reporta en PAIRS pero no cuenta como acoplamiento: no distingue coincidencia de dependencia. Fijado antes de ver resultados. | D6 |
| **Universo** | Archivos `.java` bajo `src/main/java` **vivos en el árbol del decision commit** (`git ls-tree -r <sha>`). Los tests se excluyen por defecto: el par `Clase` ↔ `ClaseTest` co-cambia por convención, no por diseño. | D3 |
| **Merges** | Excluidos (`--no-merges`). Un merge vuelve a listar cambios ya contados en sus padres; incluirlos duplicaría pares. | D2 |
| **Commits masivos** | Se excluyen del conteo los commits que tocan **más de 50** archivos del universo (barridos de licencia, migraciones, ortografía). El umbral se evalúa sobre la **huella completa** del commit, no sobre el subconjunto del episodio que se esté midiendo: ser un evento global es propiedad del commit. Sensibilidad 50 vs 100: ρ = 0.97. | D4, D9 |
| **Frontera de episodio** | El recorrido de cada artefacto focal se detiene en el commit que lo dio de alta por última vez (status `A` sobre su ruta canónica). Un **renombre continúa** el episodio; una **reintroducción abre uno nuevo y no hereda** historia. Los commits anteriores se cuentan aparte en `n_commits_episodio_previo_no_contados`. | D7 |
| **Numerador** `cc_t(f,g)` | Commits **del episodio vigente de f** en los que cambian *f* y *g*. Los pares se cuentan de forma **dirigida**: `cc(f,g)` y `cc(g,f)` pueden diferir si *f* y *g* tienen episodios de distinta longitud. | D8 |
| **Denominador** `n_t(f)` | `n_commits_e3`: commits elegibles del episodio vigente de *f* que tocan *f*. **Mismo conjunto** que recorre el numerador, de modo que `cc(f,g) / n(f) ≤ 1` siempre. No incluye los masivos excluidos (que se informan aparte en `n_commits_excluded_large`) ni los del episodio previo. | D4, D7, D8 |
| **Historias vacías** | Si `n_t(f) = 0` (el archivo existe en el corte pero no tiene commits elegibles en su episodio): `M1 = 0`, `M2 = 0.0`, `confidence` se escribe **vacío**, nunca `0`, para no confundir "sin datos" con "confianza nula". `evidence_status = ausente`. | — |
| **Archivo ausente del corte** | Si la ruta no está en el árbol del decision commit: `exists_at_decision = 0` y `evidence_status = no_aplicable`. El integrador lo registra como incidencia; la fila no describe un artefacto observable en ese corte. | — |
| **Identidad no sustentada** | Si E2 marca `identity_status = indeterminado*`, las medidas se calculan igual pero se etiquetan `evidence_status = no_verificable`: el número existe, su atribución a ese artefacto no está sustentada. | — |

### Verificación del cálculo

Tres comprobaciones independientes, no una sola:

1. **Contra conteo manual.** Los dos ejemplos de arriba (C028 y F026) se contaron a mano desde
   `git log` y coinciden con la salida del script, incluidos los commits masivos excluidos.
2. **Contra la otra familia de evidencia.** En el fixture controlado, `prior_commits` de E2 y
   `n_commits_e3` de E3 coinciden en los tres artefactos (3, 1, 1), calculados por dos
   implementaciones distintas, de dos personas distintas, sin acordar el código.
3. **Contra la identidad declarada.** El extractor deriva por su cuenta el número de episodio
   desde las altas observadas en la historia del corte y lo contrasta con el `episode_id` que
   publica E2 (`episode_check` del manifiesto). En el fixture: 0 discrepancias.

### Qué cambió respecto del Sprint 2

Antes del Sprint 3 el extractor recorría **todos** los commits ancestros que tocaban la ruta,
incluidos los anteriores a un borrado y recreación. Para un artefacto reintroducido eso
heredaba la historia del episodio muerto e inventaba acoplamiento. En el fixture, Beta pasaba
de 4 commits y `M1 = 1, M2 = 1.0` a los valores correctos de su episodio nuevo: **1 commit,
`M1 = 0`, `M2 = 0.0`**. La corrección no afecta a ningún artefacto sin reintroducción.

---

## Limitaciones

| | M1 | M2 |
|---|---|---|
| Redundancia con E2 | **Alta**: ρ = 0.96 con `prior_commits` (collections), 0.87 (lang); se satura en hotspots (CollectionUtils = 198 de 358 posibles) | Baja: ρ = −0.13 (collections), 0.33 (lang) |
| Archivos con poca historia | Puede ser alto por 1–2 barridos (SynchronizedQueue) | **Inestable**: con n = 2–4 da saltos 0.5 / 0.67 / 1.0; ρ = −0.58 con LOC en collections |
| Co-change cosmético | Lo cuenta igual | Igual |
| Familias de clases hermanas | Infla (OrPredicate ↔ AndPredicate…) | Da valores altos "por convención" |
| Identidad | Depende de `-M` por commit | Igual |

Correlaciones **exploratorias** (n = 30 por piloto, un momento). No se cambia ninguna fórmula en este
sprint; las mejoras posibles (soporte mínimo para M2, filtrar commits de Javadoc, normalizar M1) quedan
como propuesta documentada para el siguiente.

## ¿Qué aporta respecto del historial individual (E2)?

E2 describe al archivo **aislado**: cuánto cambió, cuánto churn, cuántas personas, hace cuánto.
E3 describe su **vecindario de cambio**: con quién cambia y con qué fuerza.
- **M1** añade la idea de *dispersión del impacto*, pero en ambos pilotos casi replica `prior_commits`.
- **M2** sí es información nueva (no correlaciona con E2) y apunta a dependencias fuertes como
  OrPredicate → AndPredicate (0.86), WhileClosure → ForClosure (0.83) o ArrayListIterator →
  ObjectArrayListIterator (0.80); su debilidad es la inestabilidad con poca historia.
- Que M2 aporte o no **valor incremental** sobre E1 + E2 es justo lo que debe medir el experimento
  controlado del siguiente sprint, con separación temporal.
