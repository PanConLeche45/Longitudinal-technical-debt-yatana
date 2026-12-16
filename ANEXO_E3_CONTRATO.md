# Anexo E3 al contrato de datos longitudinal

**Familia de evidencia:** E3 — hotspot / co-change
**Responsable:** Yatana Roa
**Responde a:** `LONGITUDINAL_DATA_CONTRACT.md` v1.0 (2026-12-10), lado E2 cerrado por
William Tehuatle, con cuatro reglas marcadas *«no confirmado por E3 → a criterio de la dirección»*.
**Estado:** confirmación de E3 a esas cuatro reglas, implementada y verificada.
**Fecha:** 2026-12-16

---

## 0. Nota sobre el estado del contrato

La versión 1.0 del contrato se cerró el 10 de diciembre por el lado de E2, dejando constancia de
que E3 no había confirmado a esa fecha. Este anexo no discute esa constancia: **la asume y la
cierra**. E3 acepta la clave y la superficie de unión tal como E2 las especificó, sin pedir
cambios al lado E2, y añade lo que faltaba de su lado. Lo que sigue no es una propuesta
alternativa: es la confirmación que el contrato esperaba, con la implementación y las pruebas
que la respaldan.

---

## 1. Clave de integración de E3 — **CONFIRMADA**

> Contrato §1, fila «clave», columna E3: *no confirmado*.

E3 adopta **íntegra** la clave de E2, sin añadir ni quitar campos:

```
project_id + artifact_id + episode_id + decision_sha
```

| Campo | Qué pone E3 | Nota |
|---|---|---|
| `project_id` | El del contrato | — |
| `artifact_id` | **El que publica E2**, no uno propio | E3 abandona los identificadores `C0xx` / `F0xx` del Sprint 2 |
| `episode_id` | **El que publica E2** (`<raíz>#ep<n>`) | E3 lo verifica por su cuenta (§4), no lo recalcula ni lo sobrescribe |
| `decision_sha` | SHA completo de 40 caracteres del corte | Sustituye a `decision_time` como campo de la clave |

**Cambio respecto del Sprint 2.** La clave anterior era `project + artifact_id + decision_time`,
con `decision_time` recortado a `YYYY-MM-DD`. Eso tenía dos fallos: una fecha no identifica un
commit (dos cortes del mismo día se cruzaban sin aviso) y, sin `episode_id`, un artefacto
reintroducido se unía con las medidas de su vida anterior.

`decision_time` se conserva como **campo descriptivo**, en ISO 8601 con zona horaria y tomado de
la fecha de *committer* del corte (p. ej. `2026-11-12T13:58:14+00:00`), nunca como clave.

**Evidencia:** `scripts/extract_cochange.py` (constante `CONTRACT_VERSION`, cabeceras de las dos
salidas CSV), `scripts/integrate_e1_e2_e3.py` (`KEY_FIELDS`), pruebas N4 y la que comprueba que
el `decision_sha` tiene 40 caracteres en `scripts/test_sprint3_e3.py`.

---

## 2. Acoplamiento del integrador — **CONFIRMADO**

> Contrato §2: *«Debe unir contra `E2_REGISTRO_IDENTIDAD.csv` por la clave con `episode_id`» —
> no confirmado por E3*.

Confirmado y, además, llevado un paso más atrás de lo que pedía el contrato: el registro de
identidad de E2 no entra sólo en el integrador, entra **en el extractor**. Es la lista de
artefactos focales, sustituyendo al CSV `artifact_id,path` del Sprint 2.

```
extract_cochange.py --registry <...>/E2_REGISTRO_IDENTIDAD.csv
```

De cada fila del registro, E3 toma `artifact_id`, `episode_id`, `path_at_decision` e
`identity_status`. **E3 no decide identidad.** La consume, la propaga a sus salidas y la verifica.
Que la ruta focal salga de `path_at_decision` resuelve además el caso del renombre: cada corte
mide la ruta vigente en ese corte, no una ruta fija.

El modo antiguo (`--artifacts`) se conserva **sólo** para poder reproducir las corridas del
Sprint 2; el manifiesto lo marca explícitamente como `HEREDADO (no conforme al contrato)`.

**Prevención de asociaciones entre cortes** (punto B3 del Sprint 3), en tres capas:

1. El extractor descarta las filas del registro cuyo `decision_sha` no sea el del corte que se
   está extrayendo, y **aborta** si no queda ninguna (prueba N5).
2. El integrador descarta las filas de E2, E3 o E1 con otro `decision_sha`, lo anota en
   `INTEGRATION_CHECKS` y **aborta** si una familia se queda sin filas del corte (pruebas N2, N3).
3. Una llave repetida dentro del corte **aborta sin escribir ningún CSV**, para no dejar una
   tabla de apariencia correcta (prueba N1).

---

## 3. Medidas M1 y M2 — **CONFIRMADAS Y DOCUMENTADAS**

> Contrato §2: *«Conservar; documentar k, universo, merges, commits masivos, denominadores e
> historias vacías» — no confirmado por E3*.

Los seis puntos quedan documentados en **`M_MEDIDAS_CANDIDATAS.md`, sección «Especificación de
cálculo»**, con la decisión, su motivo y la referencia al código. Resumen:

| Punto | Decisión |
|---|---|
| k | 2. Un par visto una vez se reporta pero no cuenta como acoplamiento |
| Universo | `.java` bajo `src/main/java` vivos en el árbol del corte; tests excluidos |
| Merges | Excluidos (`--no-merges`): duplicarían pares ya contados |
| Commits masivos | Se excluyen los de más de 50 archivos del universo; el umbral se evalúa sobre la huella completa del commit (ρ = 0.97 entre 50 y 100) |
| Denominadores | `n_commits_e3` recorre **el mismo conjunto** que el numerador: commits elegibles del episodio vigente. Así `cc(f,g)/n(f) ≤ 1` siempre |
| Historias vacías | `M1 = 0`, `M2 = 0.0`, `confidence` **vacío** (no `0`), `evidence_status = ausente` |

Dos decisiones nuevas del Sprint 3, derivadas de la regla de episodios del contrato:

- **Frontera de episodio (D7).** El recorrido de cada artefacto focal se detiene en su última
  alta. Antes del Sprint 3, un artefacto reintroducido heredaba la historia del episodio muerto
  e **inventaba acoplamiento**. En el fixture, Beta pasaba de `M1 = 1, M2 = 1.0` a los valores
  correctos de su episodio nuevo: `M1 = 0, M2 = 0.0`.
- **Conteo dirigido de pares (D8).** `cc(f,g)` cuenta los commits *del episodio de f*, así que
  `cc(f,g)` y `cc(g,f)` pueden diferir cuando los episodios tienen distinta longitud. Sin esto,
  el numerador y el denominador de M2 podían venir de conjuntos distintos.

---

## 4. Verificación cruzada que aporta E3

E3 no se limita a consumir la identidad de E2: la contrasta y deja constancia de la discrepancia
sin corregirla por su cuenta.

| Verificación | Qué hace | Dónde queda |
|---|---|---|
| **Ancestría** | Comprueba que cada commit usado pertenece a `git rev-list <decision_sha>`, en vez de darlo por supuesto. Falla cerrada | `ancestry_check` del manifiesto |
| **Temporal** | Ninguna fecha de autor ni de committer posterior al corte. Falla cerrada | `temporal_check` |
| **Episodios** | Deriva el nº de episodio desde las altas observadas en la historia del corte y lo contrasta con el `episode_id` de E2 | `episode_check` |
| **Linaje E2 vs E3** | Compara `prior_commits` con `n_commits_e3 + n_commits_excluded_large`; marca `REVISAR_LINAJE` cuando divergen | columna del CSV integrado |

El contraste de linaje **sólo ahora es legítimo**: desde el Sprint 3 ambas familias acotan la
historia al mismo episodio, así que compara cantidades comparables. En el Sprint 2 comparaba un
historial con frontera de episodio (E2) contra uno sin ella (E3), y parte de las divergencias
que marcaba venían de esa diferencia, no de un problema de linaje.

---

## 5. `evidence_status` para E3 — propuesta

El contrato fija los valores (`observado` / `ausente` / `no_aplicable` / `no_verificable`) pero no
qué significan para E3. Propuesta, implementada:

| Valor | Cuándo | Lectura |
|---|---|---|
| `observado` | La ruta vive en el corte, la identidad está sustentada y hay ≥ 1 commit elegible en el episodio | La medida describe al artefacto |
| `ausente` | La ruta vive en el corte, pero su episodio no tiene commits elegibles | Cero observado, no falta de dato |
| `no_verificable` | `identity_status` de E2 empieza por `indeterminado` | El número existe; su atribución no está sustentada |
| `no_aplicable` | La ruta no está en el árbol del corte | La fila no describe un artefacto observable |

La distinción que importa, y que el contrato pide para E1 en su §2, es la de las dos primeras
filas: **`ausente` es un cero observado; `no_aplicable` y `no_verificable` son ausencia de dato.**
No deben promediarse juntos.

---

## 6. Lo que E3 **no** confirma, y por qué

Para que quede dicho y no se dé por supuesto:

- **Métricas E1** (contrato §2). E3 no habla por E1. Lo único que E3 fija es cómo las consume el
  integrador: por la clave completa si el CSV de E1 trae `episode_id`, y si no —el caso de una
  exportación de SonarQube, que no conoce episodios— por `decision_sha + path_at_decision`,
  dejándolo registrado en `e1_join`. Es válido porque la ruta es única en el árbol de un commit,
  pero la trazabilidad por episodio la aportan E2 y E3, no E1.
- **Cuál es el piloto oficial** (commons-collections o commons-lang). Sigue pendiente de la
  dirección desde el Sprint 2.
- **Qué hacer con los casos marcados `REVISAR_LINAJE`**: excluirlos del análisis o sólo marcarlos.
  E3 los marca; la decisión no es suya. Pendiente de la dirección desde el Sprint 2.
- **La serie de cortes T0…Tn.** Este anexo cierra la mecánica de *un* corte y la prevención de
  cruces *entre* cortes, pero la serie completa aún no está generada.
- **Las preguntas de investigación** de la preparación experimental, que son trabajo conjunto.

Conforme a la indicación de la dirección, **no se han entrenado modelos predictivos, ni
incorporado métricas nuevas, ni iniciado la evaluación experimental.**

---

## 7. Cómo reproducir todo esto

Sin ningún clon externo ni salida previa; sólo git y Python:

```bash
python3 sprint2_E3/scripts/test_sprint3_e3.py
```

Construye el repositorio controlado del anexo `EXPECTED_FIXTURE.md` acordado con E2, corre el
extractor y el integrador, y comprueba 19 casos (12 positivos, 7 negativos). Salida esperada:
`RESULTADO: 19/19 pruebas pasan (7 negativas)`.
