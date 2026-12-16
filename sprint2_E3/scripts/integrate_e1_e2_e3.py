#!/usr/bin/env python3
"""
integrate_e1_e2_e3.py — Tabla integrada E1 + E2 + E3 (trabajo conjunto)

Llave de integración (LONGITUDINAL_DATA_CONTRACT.md v1.0):
    project_id + artifact_id + episode_id + decision_sha

Lo que impide esta versión (Sprint 3, punto B3):
  * Duplicados: dos filas con la misma llave abortan la integración (fail-closed).
  * Asociaciones entre cortes: toda fila cuyo decision_sha no sea el del corte que
    se está integrando se rechaza. Antes la llave usaba la FECHA (decision_time
    recortado a 10 caracteres), de modo que dos cortes del mismo día, o un corte
    identificado sólo por fecha, podían cruzarse sin que nada lo advirtiera.
  * Herencia de historia entre episodios: la llave incluye episode_id, así que una
    reintroducción (#ep2) no se une con las medidas del episodio anterior.

Entradas
  --e2   CSV de E2 conforme al contrato (E2_DATASET_CONTRATO.csv): project_id,
         artifact_id, episode_id, decision_sha, path_at_decision, ...
  --e3   E3_COCHANGE_FEATURES_<tag>.csv (salida de extract_cochange.py)
  --e3-manifest  JSON del extractor (de ahí salen decision_sha y decision_time)
  --e1   (opcional) CSV de métricas estáticas. Se une por la llave completa si trae
         episode_id; si no (p. ej. una exportación de SonarQube, que no conoce
         episodios), se une por decision_sha + path_at_decision y así se registra.
         Si NO se entrega, se calcula un E1 PROVISIONAL (líneas físicas y no vacías
         del archivo en el decision commit) sólo para probar la integración.
Salida
  INTEGRATED_E1_E2_E3_<tag>.csv  +  INTEGRATION_CHECKS_<tag>.json
"""
import argparse, csv, json, os, subprocess, sys

CONTRACT_VERSION = "1.0"
KEY_FIELDS = ("project_id", "artifact_id", "episode_id", "decision_sha")


def read_csv(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def same_sha(x, y):
    x, y = (x or "").strip(), (y or "").strip()
    return bool(x) and bool(y) and (x == y or x.startswith(y) or y.startswith(x))


def key_of(r, project, familia):
    """Llave del contrato. Falla de forma explícita si falta una columna de la llave."""
    proj = (r.get("project_id") or r.get("project") or project).strip()
    aid = (r.get("artifact_id") or "").strip()
    ep = (r.get("episode_id") or "").strip()
    sha = (r.get("decision_sha") or "").strip()
    faltan = [n for n, v in zip(("artifact_id", "episode_id", "decision_sha"), (aid, ep, sha)) if not v]
    if faltan:
        sys.exit(f"LLAVE INCOMPLETA en {familia}: faltan {faltan} en la fila {r}. "
                 f"El contrato v{CONTRACT_VERSION} exige {list(KEY_FIELDS)}.")
    return (proj, aid, ep, sha)


def cargar(path, project, familia, sha_corte, checks):
    """Lee una familia de evidencia, rechaza duplicados y descarta filas de otros cortes."""
    tabla, fuera_de_corte = {}, 0
    for r in read_csv(path):
        k = key_of(r, project, familia)
        if not same_sha(k[3], sha_corte):
            fuera_de_corte += 1
            continue
        if k in tabla:
            sys.exit(f"LLAVE DUPLICADA en {familia}: {k}. La llave "
                     f"{'+'.join(KEY_FIELDS)} debe ser única; corrige el origen antes de integrar.")
        tabla[k] = r
    checks[f"filas_descartadas_otro_corte_{familia}"] = fuera_de_corte
    if fuera_de_corte:
        checks["notas"].append(
            f"{familia}: se descartaron {fuera_de_corte} filas con un decision_sha distinto de "
            f"{sha_corte[:9]} (prevención de asociaciones entre cortes).")
    if not tabla:
        sys.exit(f"{familia} no aporta ninguna fila del corte {sha_corte[:9]}: "
                 f"revisa que las tres familias hablen del mismo decision_sha.")
    return tabla


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="project_id del contrato")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--e2", required=True)
    ap.add_argument("--e3", required=True)
    ap.add_argument("--e3-manifest", required=True)
    ap.add_argument("--e1")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    man = json.load(open(a.e3_manifest, encoding="utf-8"))
    sha = man["decision_sha"]
    dt = man["decision_time"]
    tag = f'{a.project}_{dt[:10]}_mf{man["params"]["max_files"]}'

    checks = {"contract_version": CONTRACT_VERSION,
              "integration_key": list(KEY_FIELDS),
              "decision_sha": sha, "decision_time": dt,
              "issues": [], "notas": []}
    if man.get("contract_version") != CONTRACT_VERSION:
        checks["issues"].append(
            f"el manifiesto de E3 declara contract_version={man.get('contract_version')!r} "
            f"y el integrador espera {CONTRACT_VERSION!r}")
    if not man["temporal_check"]["all_dates_le_decision_time"]:
        checks["issues"].append("E3 usa commits posteriores al decision_time")
    if not man["temporal_check"].get("only_ancestors_of_decision_commit", True):
        checks["issues"].append("E3 usó commits que no son ancestros del decision commit")
    epc = man.get("episode_check", {})
    if epc.get("mismatches"):
        checks["issues"].append(
            f"{epc['mismatches']} artefactos con nº de episodio declarado por E2 distinto "
            f"de las altas observadas por E3: {epc.get('examples_mismatches', [])[:3]}")

    e2 = cargar(a.e2, a.project, "E2", sha, checks)
    e3 = cargar(a.e3, a.project, "E3", sha, checks)

    # ---- E1: llave completa si la trae; si no, por ruta dentro del mismo corte ----
    e1, e1_por_ruta = {}, {}
    e1_source, e1_join = "provisional_git_show", "n/a"
    if a.e1:
        e1_source = os.path.basename(a.e1)
        filas = read_csv(a.e1)
        tiene_ep = bool(filas) and "episode_id" in filas[0] and any(r.get("episode_id") for r in filas)
        e1_join = "llave_completa" if tiene_ep else "decision_sha+path_at_decision"
        for r in filas:
            rsha = (r.get("decision_sha") or "").strip()
            if rsha and not same_sha(rsha, sha):
                continue
            if tiene_ep:
                e1[key_of(r, a.project, "E1")] = r
            else:
                p = (r.get("path_at_decision") or r.get("path") or r.get("file_path") or "").strip()
                if p:
                    e1_por_ruta[p] = r
    checks["e1_source"] = e1_source
    checks["e1_join"] = e1_join
    if e1_join == "decision_sha+path_at_decision":
        checks["notas"].append(
            "E1 no trae episode_id (es una exportación por archivo): se unió por ruta dentro "
            "del mismo corte. Válido porque la ruta es única en el árbol de un commit, pero "
            "la trazabilidad por episodio la aportan E2 y E3, no E1.")
    checks["keys_e2"] = len(e2)
    checks["keys_e3"] = len(e3)

    # ---- Unión ---------------------------------------------------------------
    rows = []
    for key in sorted(set(e2) | set(e3)):
        r2, r3 = e2.get(key), e3.get(key)
        if r2 is None or r3 is None:
            checks["issues"].append(
                f"llave sin pareja: {key[1]} {key[2]} (E2={'sí' if r2 else 'no'}, E3={'sí' if r3 else 'no'})")
            continue
        p2 = (r2.get("path_at_decision") or r2.get("path") or "").strip()
        p3 = (r3.get("path_at_decision") or r3.get("path") or "").strip()
        if p2 and p3 and p2 != p3:
            checks["issues"].append(f"{key[1]} {key[2]}: ruta distinta entre E2 ({p2}) y E3 ({p3})")
        path = p2 or p3
        row = {"project_id": key[0], "artifact_id": key[1], "episode_id": key[2],
               "decision_sha": key[3], "decision_time": dt, "path_at_decision": path}

        # Campos de identidad y elegibilidad del contrato (los fija E2)
        for k in ("eligibility_status", "motivo", "identity_status", "change_type"):
            if k in r2:
                row[k] = r2[k]
        if r2.get("eligibility_status") not in (None, "", "elegible"):
            checks["issues"].append(
                f"{key[1]} {key[2]}: E2 lo marca como {r2.get('eligibility_status')} "
                f"({r2.get('motivo')}); no debería integrarse como observación del corte")

        # ---- E1
        if a.e1:
            src = e1.get(key) if e1_join == "llave_completa" else e1_por_ruta.get(path)
            if src is None:
                checks["issues"].append(f"{key[1]} {key[2]}: sin métricas E1 en {e1_source}")
                src = {}
            for k, v in src.items():
                if k not in KEY_FIELDS and k not in ("project", "path", "file_path",
                                                     "path_at_decision", "decision_time"):
                    row[f"e1_{k}"] = v
        else:
            txt = subprocess.run(["git", "-C", a.repo, "show", f"{sha}:{path}"],
                                 capture_output=True, text=True).stdout
            lines = txt.splitlines()
            row["e1_prov_loc_physical"] = len(lines)
            row["e1_prov_loc_nonblank"] = sum(1 for l in lines if l.strip())

        # ---- E2 (William)
        for k in ("prior_commits", "lines_added", "lines_deleted", "churn",
                  "days_since_last_change", "distinct_contributors",
                  "prior_commits_follow_heredado", "estrato"):
            if k in r2:
                row[f"e2_{k}"] = r2[k]
        # ---- E3 (Yatana)
        for k in ("evidence_status", "exists_at_decision", "n_commits_e3",
                  "n_commits_excluded_large", "n_commits_episodio_previo_no_contados",
                  "ccd_k2", "max_conf_k2", "top_partner", "top_partner_count",
                  "episode_start_sha"):
            if k in r3:
                row[f"e3_{k}"] = r3[k]
        if r3.get("exists_at_decision") not in (None, "", "1"):
            checks["issues"].append(
                f"{key[1]} {key[2]}: el archivo no existe en el árbol de {sha[:9]} "
                f"(exists_at_decision={r3.get('exists_at_decision')})")

        # ---- Chequeo cruzado de identidad E2 vs E3 (no corrige, sólo marca)
        # Desde el Sprint 3 ambas familias acotan la historia al mismo episodio, así que
        # la comparación es por fin entre cantidades comparables. E2 cuenta también los
        # commits masivos, que E3 excluye: se suman de vuelta para contrastar.
        try:
            pc = int(r2["prior_commits"])
            n3 = int(r3["n_commits_e3"]) + int(r3.get("n_commits_excluded_large") or 0)
        except (KeyError, ValueError):
            row["check_e2_minus_e3"] = ""
            row["check_e2_vs_e3_history"] = "sin_datos"
        else:
            row["check_e2_minus_e3"] = pc - n3
            flag = n3 > 0 and pc > 1.25 * n3 and pc - n3 >= 5
            row["check_e2_vs_e3_history"] = "REVISAR_LINAJE" if flag else "ok"
        rows.append(row)

    if not rows:
        sys.exit(f"La integración del corte {sha[:9]} no produjo ninguna fila: "
                 f"revisa las llaves de E2 y E3 ({len(e2)} y {len(e3)} llaves leídas).")

    os.makedirs(a.out, exist_ok=True)
    outp = os.path.join(a.out, f"INTEGRATED_E1_E2_E3_{tag}.csv")
    with open(outp, "w", newline="", encoding="utf-8") as fh:
        cols = []
        for r in rows:
            cols += [k for k in r if k not in cols]
        w = csv.DictWriter(fh, fieldnames=cols, restval="")
        w.writeheader(); w.writerows(rows)
    checks["rows"] = len(rows)
    checks["flagged_lineage"] = [f'{r["artifact_id"]} {r["episode_id"]}' for r in rows
                                 if r.get("check_e2_vs_e3_history") == "REVISAR_LINAJE"]
    checks["evidence_status_resumen"] = {}
    for r in rows:
        v = r.get("e3_evidence_status", "")
        checks["evidence_status_resumen"][v] = checks["evidence_status_resumen"].get(v, 0) + 1
    json.dump(checks, open(os.path.join(a.out, f"INTEGRATION_CHECKS_{tag}.json"), "w",
                           encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps(checks, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
