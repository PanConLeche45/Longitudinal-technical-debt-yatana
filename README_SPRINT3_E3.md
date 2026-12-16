# Sprint 3 — Línea E3: corrección y validación frente al contrato de datos

**Estudiante:** Yatana Roa Moreno · ZS23020600
**Asesor:** Prof. Martín Mancilla Gómez
**Rama:** `sprint3-e3` · **Contrato de referencia:** `LONGITUDINAL_DATA_CONTRACT.md` v1.0 (lado E2, William Tehuatle)
**Fecha:** 2026-12-16

Formato del índice: entregable → estado → archivo → rama y commit → evidencia verificable → pendiente residual.

---

## Resumen en una línea

E3 confirma e implementa las cuatro reglas que el contrato v1.0 había dejado marcadas como
*«no confirmado por E3»*: adopta la clave con `episode_id` y `decision_sha`, une contra
`E2_REGISTRO_IDENTIDAD.csv`, documenta M1/M2 y corrige una herencia de historia entre episodios
que el propio contrato permitió detectar.

---

## B1 · Extractor adaptado a la identidad por episodios

| | |
|---|---|
| **Estado** | Completo |
| **Archivo** | `sprint2_E3/scripts/extract_cochange.py` |
| **Rama y commit** | `sprint3-e3` · *(ver commit de esta entrega)* |
| **Evidencia** | El manifiesto de cada corrida trae `contract_version: "1.0"`, `integration_key` con los cuatro campos e `identity_source` con el nombre del registro de E2 consumido. Pruebas: `decision_sha` de 40 caracteres y `decision_time` en ISO con zona horaria en `scripts/test_sprint3_e3.py`. |
| **Pendiente residual** | El modo heredado `--artifacts` sigue disponible para reproducir el Sprint 2; el manifiesto lo marca como no conforme al contrato. |

**Qué cambió.** Los artefactos focales ya no salen de un CSV `artifact_id,path` propio, sino de
`E2_REGISTRO_IDENTIDAD.csv`. E3 toma de ahí `artifact_id`, `episode_id`, `path_at_decision` e
`identity_status`: **no decide identidad, la consume y la verifica.** Que la ruta focal venga de
`path_at_decision` resuelve el renombre, porque cada corte mide la ruta vigente en ese corte.

**El hallazgo de fondo.** Al adaptar el extractor apareció un defecto propio que el contrato
permitió ver: el recorrido **heredaba la historia entre episodios**. Contaba todos los commits
ancestros que tocaban la ruta, incluidos los anteriores a un borrado y recreación, de modo que un
artefacto reintroducido arrastraba la vida del episodio muerto e **inventaba acoplamiento**.
Corregido con la decisión de diseño **D7**: el recorrido de cada artefacto focal se detiene en su
última alta. En el ejemplo controlado, Beta pasaba de 4 commits y `M1 = 1, M2 = 1.0` a los valores
correctos de su episodio nuevo: **1 commit, `M1 = 0`, `M2 = 0.0`**. No afecta a ningún artefacto
sin reintroducción.

---

## B2 · Verificación de las dos medidas de co-change

| | |
|---|---|
| **Estado** | Completo |
| **Archivo** | `sprint2_E3/M_MEDIDAS_CANDIDATAS.md`, sección «Especificación de cálculo (Sprint 3, contrato de datos v1.0)» |
| **Rama y commit** | `sprint3-e3` · *(ver commit de esta entrega)* |
| **Evidencia** | Tabla con los seis puntos que pide el contrato (k, universo, merges, commits masivos, denominadores e historias vacías), cada uno con su decisión, su motivo y la referencia al código. Verificación por tres vías independientes: conteo manual (C028 y F026), acuerdo con E2 y contraste del nº de episodio. |
| **Pendiente residual** | Las mejoras posibles de las medidas (soporte mínimo para M2, filtrar commits cosméticos, normalizar M1) siguen como propuesta documentada; no se tocan fórmulas en este sprint. |

Dos decisiones nuevas, derivadas de la regla de episodios: **D7** (frontera de episodio) y **D8**
(conteo dirigido de pares, para que numerador y denominador de M2 recorran el mismo conjunto).

---

## B3 · Integrador sin duplicados ni cruces entre cortes

| | |
|---|---|
| **Estado** | Completo |
| **Archivo** | `sprint2_E3/scripts/integrate_e1_e2_e3.py` |
| **Rama y commit** | `sprint3-e3` · *(ver commit de esta entrega)* |
| **Evidencia** | Pruebas N1 a N5 de `scripts/test_sprint3_e3.py`. `INTEGRATION_CHECKS_*.json` informa `filas_descartadas_otro_corte_E2/E3`, `e1_join` y el resumen de `evidence_status`. |
| **Pendiente residual** | Ninguno en la mecánica de un corte. La serie completa T0…Tn todavía no está generada. |

Tres capas de protección:

1. El extractor descarta las filas del registro de otro `decision_sha` y **aborta** si no queda ninguna.
2. El integrador descarta las filas de otro corte, lo anota, y **aborta** si una familia se queda sin filas.
3. Una llave repetida **aborta sin escribir ningún CSV**, para no dejar una tabla de apariencia correcta.

La clave pasó de `project + artifact_id + decision_time` (con la fecha recortada a 10 caracteres) a
`project_id + artifact_id + episode_id + decision_sha`. La fecha no identifica un commit, y sin
`episode_id` una reintroducción se unía con las medidas de su vida anterior.

---

## Contrato de datos completado por el lado de E3

| | |
|---|---|
| **Estado** | Completo |
| **Archivo** | `ANEXO_E3_CONTRATO.md` (raíz del repositorio, junto al contrato de E2) |
| **Rama y commit** | `sprint3-e3` · *(ver commit de esta entrega)* |
| **Evidencia** | Responde una por una a las cuatro reglas marcadas «no confirmado por E3» en el contrato v1.0: clave de E3, acoplamiento del integrador, medidas M1/M2 y — lo que E3 **no** confirma — las métricas E1. Incluye la propuesta de `evidence_status` para E3. |
| **Pendiente residual** | Las métricas E1 siguen sin confirmar; E3 sólo fija cómo las consume el integrador. |

---

## Datos de prueba sencillos

| | |
|---|---|
| **Estado** | Completo |
| **Archivo** | `sprint2_E3/scripts/test_sprint3_e3.py` |
| **Rama y commit** | `sprint3-e3` · *(ver commit de esta entrega)* |
| **Evidencia** | `RESULTADO: 19/19 pruebas pasan (7 negativas)`. No necesita ningún clon externo ni salida previa: construye su propio repositorio controlado, el mismo del anexo `EXPECTED_FIXTURE.md` acordado con E2. |
| **Pendiente residual** | Ninguno. `scripts/test_integracion.sh` queda como envoltura del comando antiguo. |

```bash
python3 sprint2_E3/scripts/test_sprint3_e3.py     # o: py sprint2_E3/scripts/test_sprint3_e3.py
```

**Positivas (12).** Reintroducción sin herencia · renombre que continúa el episodio · acuerdo entre
`prior_commits` de E2 y `n_commits_e3` de E3 en los tres artefactos · el nº de episodio que E3
deriva por su cuenta coincide con el que declara E2 · M1/M2 con los valores esperados ·
`evidence_status` correcto · `decision_time` con zona horaria · `decision_sha` completo ·
determinismo entre corridas · integración con 0 incidencias.

**Negativas (7).** Llave duplicada → aborta sin escribir CSV · fila de otro corte → se descarta y
queda anotada · todas las filas de otro corte → aborta · falta `episode_id` → aborta ·
registro de identidad de otro corte → aborta · `exists_at_decision = 0` → queda en incidencias ·
artefacto no elegible en E2 → queda en incidencias.

---

## Dificultades y decisiones que no me corresponden

1. **El contrato se cerró sin la confirmación de E3.** La versión 1.0 es del 10 de diciembre y deja
   constancia de ello. Este anexo asume esa constancia y la cierra: E3 acepta la clave y la
   superficie de unión tal como E2 las especificó, sin pedir cambios al lado E2.
2. **Qué hacer con los casos marcados `REVISAR_LINAJE`**: excluirlos del análisis o sólo marcarlos.
   E3 los marca; la decisión es de la dirección. Pendiente desde el Sprint 2.
3. **Cuál es el piloto oficial**, commons-collections o commons-lang. Pendiente desde el Sprint 2.
4. **Las métricas E1** siguen sin confirmar en el contrato. E3 fija únicamente cómo las consume el
   integrador, y deja registrado en `e1_join` cuando la unión fue por ruta y no por la clave completa.
5. **La serie de cortes T0…Tn** no está generada. Este sprint cierra la mecánica de un corte y la
   prevención de cruces entre cortes.
6. **Las preguntas de investigación** de la preparación experimental son trabajo conjunto con E2.

Conforme a la indicación de la dirección, **no se han entrenado modelos predictivos, ni incorporado
métricas nuevas, ni iniciado la evaluación experimental.**
