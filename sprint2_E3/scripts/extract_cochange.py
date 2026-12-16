#!/usr/bin/env python3
"""
extract_cochange.py — Extractor de co-change (familia de evidencia E3)
Proyecto: Gestión de la Deuda Técnica (continuidad post-CIMPS) — línea hotspot/co-change
Autora: Yatana Roa

Qué hace
--------
Para un proyecto y un corte histórico (definido por un commit/tag exacto), recorre
ÚNICAMENTE los commits ancestros de ese commit (es decir, la historia disponible
en ese momento) y cuenta, para cada artefacto focal, con qué otros archivos cambió
en el mismo commit y cuántas veces.

Desde el Sprint 3 el extractor se alinea con LONGITUDINAL_DATA_CONTRACT.md:
la llave de integración es project_id + artifact_id + episode_id + decision_sha
y los artefactos focales se leen del registro de identidad que publica E2
(E2_REGISTRO_IDENTIDAD.csv), no de una lista de rutas.

Salidas (en --out):
  E3_COCHANGE_PAIRS_<tag>.csv     llave + path_at_decision, cochanged_file,
                                  cochange_count, n_commits_focal, confidence
  E3_COCHANGE_FEATURES_<tag>.csv  llave + path_at_decision, identity_status,
                                  evidence_status, exists_at_decision, n_commits_e3,
                                  ccd_k2 (M1), max_conf_k2 (M2), top_partner
  E3_COMMITS_USED_<tag>.csv       lista de commits usados (sha, fechas, nº de archivos)
  E3_RUN_MANIFEST_<tag>.json      provenance: versiones, comandos, parámetros, rangos,
                                  verificación temporal, de ancestría y de episodios

Decisiones de diseño (todas fijadas ANTES de ver resultados; ver README):
  D1  Transacción = un commit (no ventanas de tiempo).
  D2  Se excluyen merges (--no-merges): un merge repite cambios ya contados.
  D3  Universo = archivos .java bajo src/main/java que existen en el árbol del decision commit.
      Los tests se excluyen por defecto (el par Clase↔ClaseTest co-cambia por convención).
  D4  Commits con más de --max-files archivos del universo se excluyen del conteo (eventos
      globales: cambio de licencia, migraciones). Umbral por defecto 50 (decisión D-04 de G1A);
      100 (D'Ambros et al., 2009) se corre como análisis de sensibilidad.
  D5  Renombres/movimientos: rename detection de Git (-M) y mapeo de rutas antiguas a la
      ruta vigente en el decision commit. Un renombre CONTINÚA el episodio.
  D6  Umbral mínimo de repetición k = 2 para las medidas M1/M2 (un par visto una sola vez
      se reporta en PAIRS pero no cuenta como acoplamiento).
  D7  (Sprint 3) Frontera de episodio: una reintroducción ABRE un episodio nuevo y NO hereda
      la historia del anterior. El recorrido de cada artefacto focal se detiene en el commit
      que lo añadió por última vez (status 'A' sobre su ruta canónica). Los commits anteriores
      a esa alta pertenecen a un episodio previo y no se cuentan. Regla tomada de
      LONGITUDINAL_DATA_CONTRACT.md §identidad; antes del Sprint 3 el extractor heredaba
      esa historia.
  D8  (Sprint 3) Los pares se cuentan de forma DIRIGIDA: pair_count[(f, g)] es el número de
      commits DEL EPISODIO VIGENTE DE f en los que f y g cambiaron juntos. Así el denominador
      de M2 (n_commits_e3 de f) corresponde exactamente al numerador, también cuando f y g
      tienen episodios de distinta longitud.
  D9  (Sprint 3) El umbral de commit masivo (D4) se evalúa sobre la huella COMPLETA del commit
      en el universo, no sobre el subconjunto que queda tras aplicar D7: que un commit sea un
      evento global es una propiedad del commit, no del artefacto que se esté midiendo.
"""
import argparse, csv, json, os, platform, re, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

CONTRACT_VERSION = "1.0"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True,
                          capture_output=True, text=True).stdout


def git_opt(repo, *args, default=""):
    """Como git(), pero devuelve `default` si el comando falla (p. ej. un repositorio
       de prueba sin remoto configurado)."""
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else default


def episode_number(episode_id):
    """Devuelve n de '<raíz>#ep<n>', o None si no sigue el formato del contrato."""
    m = re.search(r"#ep(\d+)$", episode_id or "")
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="ruta al clon local (solo lectura)")
    ap.add_argument("--project", required=True, help="project_id del contrato")
    ap.add_argument("--decision-ref", required=True, help="tag o SHA que define el corte")
    ap.add_argument("--registry", help="E2_REGISTRO_IDENTIDAD.csv (superficie de unión del "
                                       "contrato): project_id, artifact_id, episode_id, "
                                       "decision_sha, path_at_decision, identity_status")
    ap.add_argument("--artifacts", help="MODO HEREDADO (pre-contrato): CSV artifact_id,path. "
                                        "Sin episode_id; se marca como no conforme en el manifiesto.")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-files", type=int, default=50,
                    help="umbral de commit masivo; 50 = decisión D-04 de G1A, 100 = D'Ambros et al. (sensibilidad)")
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--include-tests", action="store_true")
    ap.add_argument("--roots", default="src/main/java/",
                    help="prefijos del universo, separados por comas")
    a = ap.parse_args()
    if bool(a.registry) == bool(a.artifacts):
        sys.exit("Indica exactamente uno: --registry (modo contrato) o --artifacts (heredado).")
    os.makedirs(a.out, exist_ok=True)

    sha = git(a.repo, "rev-list", "-1", a.decision_ref).strip()
    dt_iso = git(a.repo, "log", "-1", "--format=%cI", sha).strip()
    decision_dt = datetime.fromisoformat(dt_iso)
    decision_day = decision_dt.date().isoformat()
    tag = f"{a.project}_{decision_day}_mf{a.max_files}"

    # Universo: archivos vivos en el decision commit
    tree = git(a.repo, "ls-tree", "-r", "--name-only", sha).splitlines()
    roots = tuple(r for r in (x.strip() for x in a.roots.split(",")) if r)
    if not roots:
        roots = ("",)      # --roots "" => sin filtro de prefijo (repositorios de prueba)
    if a.include_tests:
        roots = roots + tuple(r.replace("/main/", "/test/") for r in roots if "/main/" in r)
    universe = {p for p in tree if p.endswith(".java") and p.startswith(roots)}

    # ---- Artefactos focales -------------------------------------------------
    # (artifact_id, episode_id, path_at_decision, identity_status)
    artifacts, registry_rows_other_cuts = [], 0
    if a.registry:
        with open(a.registry, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                proj = (r.get("project_id") or r.get("project") or "").strip()
                rsha = (r.get("decision_sha") or "").strip()
                if proj and proj != a.project:
                    continue
                # Filtro por corte: una fila de OTRO decision_sha no pertenece a esta
                # ejecución. Sin este filtro se producirían asociaciones entre cortes,
                # que es justo lo que el integrador debe impedir (punto B3).
                if not (rsha == sha or sha.startswith(rsha) or rsha.startswith(sha)):
                    registry_rows_other_cuts += 1
                    continue
                artifacts.append((
                    (r.get("artifact_id") or "").strip(),
                    (r.get("episode_id") or "").strip(),
                    (r.get("path_at_decision") or r.get("path") or "").strip(),
                    (r.get("identity_status") or "").strip(),
                ))
        if not artifacts:
            sys.exit(f"El registro de identidad no trae ninguna fila para decision_sha="
                     f"{sha[:9]} (se descartaron {registry_rows_other_cuts} filas de otros "
                     f"cortes). Verifica que --decision-ref y el registro hablen del mismo corte.")
    else:
        with open(a.artifacts, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                artifacts.append(((r.get("artifact_id") or r.get("entity_id") or "").strip(),
                                  "", (r.get("path") or r.get("file_path") or "").strip(), ""))

    keys = [(aid, ep) for aid, ep, _p, _s in artifacts]
    if len(keys) != len(set(keys)):
        dup = sorted({k for k in keys if keys.count(k) > 1})
        sys.exit(f"Llave focal duplicada {dup}: project_id+artifact_id+episode_id+decision_sha "
                 f"debe ser única dentro de un corte; corrige el registro antes de extraer.")
    focal_paths = {p for _a, _e, p, _s in artifacts}

    # ---- Historia disponible: SOLO ancestros del decision commit -------------
    log_cmd = ["log", "--no-merges", "-M", "--name-status",
               "--format=@@%H|%cI|%aI", sha]
    raw = git(a.repo, *log_cmd)

    commits = []  # (sha, cdate, adate, [(status, paths...)])
    cur = None
    for line in raw.splitlines():
        if line.startswith("@@"):
            h, cd, ad = line[2:].split("|")
            cur = [h, cd, ad, []]
            commits.append(cur)
        elif line.strip() and cur is not None:
            parts = line.split("\t")
            cur[3].append((parts[0], parts[1:]))

    # D5: mapeo de rutas históricas -> ruta vigente en el decision commit
    canon = {}
    def c(p):
        return canon.get(p, p)

    pair_count = Counter()       # D8: dirigido, (focal, partner)
    n_commits = Counter()
    n_large = Counter()          # commits masivos excluidos que tocaron cada archivo
    n_adds = Counter()           # altas vistas por ruta (para contrastar el nº de episodio)
    episode_start = {}           # ruta -> sha del commit que abrió el episodio vigente
    closed = set()               # rutas cuyo episodio vigente ya quedó atrás (D7)
    n_skipped_prior_episode = Counter()
    used, excluded_large = [], []

    for h, cd, ad, entries in commits:          # de más reciente a más antiguo
        touched, added_here = set(), set()
        for st, paths in entries:
            if st.startswith("R") or st.startswith("C"):
                old, new = paths[0], paths[1]
                cn = c(new)
                touched.add(cn)
                if st.startswith("R"):
                    canon[old] = cn            # D5: commits más antiguos verán 'old' como 'cn'
            else:
                cn = c(paths[0])
                touched.add(cn)
                if st.startswith("A"):
                    added_here.add(cn)
        s = touched & universe                 # huella completa del commit (D9)
        if not s:
            continue
        for f in added_here & universe:
            n_adds[f] += 1
        s_eff = s - closed                     # D7: sólo el episodio vigente de cada focal
        for f in s & closed:
            if f in focal_paths:
                n_skipped_prior_episode[f] += 1
        if len(s) > a.max_files:
            excluded_large.append((h, cd, len(s)))
            for f in s_eff:
                n_large[f] += 1
        else:
            used.append((h, cd, ad, len(s)))
            for f in s_eff:
                n_commits[f] += 1
                for g in s:
                    if g != f:
                        pair_count[(f, g)] += 1
        for f in added_here & universe:        # el alta cuenta; lo anterior ya no (D7)
            if f not in closed:
                episode_start[f] = h
                closed.add(f)

    if not used:
        sys.exit(f"No quedó ningún commit utilizable para {sha[:9]}: revisa --roots y el universo.")

    # ---- Verificaciones de cierre -------------------------------------------
    max_cdate = max(datetime.fromisoformat(u[1]) for u in used)
    max_adate = max(datetime.fromisoformat(u[2]) for u in used)

    # Ancestría: que cada commit usado pertenezca de hecho a la historia del
    # decision_sha, en lugar de darlo por supuesto porque `git log <sha>` sólo
    # recorre ancestros (petición de M. Mancilla, Sprint 2 punto 1).
    ancestors = set(git(a.repo, "rev-list", sha).split())
    non_ancestors = [h for h, _cd, _ad, _k in used if h not in ancestors]
    ancestry_ok = not non_ancestors
    temporal_ok = max_cdate <= decision_dt and max_adate <= decision_dt
    newer = git(a.repo, "rev-list", "--count", "--no-merges", f"{sha}..HEAD").strip()

    # Episodios: contrastar el nº de episodio que declara E2 con las altas observadas
    # en la historia de este corte. No corrige nada; marca la discrepancia.
    episode_mismatches = []
    for aid, ep, path, _st in artifacts:
        n = episode_number(ep)
        if n is None:
            continue
        observed = n_adds.get(path, 0) or 1     # sin altas visibles => episodio 1
        if observed != n:
            episode_mismatches.append({"artifact_id": aid, "episode_id": ep,
                                       "path_at_decision": path,
                                       "episodio_declarado_por_e2": n,
                                       "altas_observadas_en_esta_historia": observed})

    partners = defaultdict(Counter)
    for (f, g), n in pair_count.items():
        partners[f][g] = n

    # ---- Salidas ------------------------------------------------------------
    manifest_name = f"E3_RUN_MANIFEST_{tag}.json"
    pairs_path = os.path.join(a.out, f"E3_COCHANGE_PAIRS_{tag}.csv")
    feats_path = os.path.join(a.out, f"E3_COCHANGE_FEATURES_{tag}.csv")
    with open(pairs_path, "w", newline="", encoding="utf-8") as fp, \
         open(feats_path, "w", newline="", encoding="utf-8") as ff:
        wp, wf = csv.writer(fp), csv.writer(ff)
        wp.writerow(["project_id", "artifact_id", "episode_id", "decision_sha", "decision_time",
                     "path_at_decision", "cochanged_file", "cochange_count",
                     "n_commits_focal", "confidence"])
        wf.writerow(["project_id", "artifact_id", "episode_id", "decision_sha", "decision_time",
                     "path_at_decision", "identity_status", "evidence_status",
                     "exists_at_decision", "n_commits_e3", "n_commits_excluded_large",
                     "n_commits_episodio_previo_no_contados", "n_partners_any",
                     f"ccd_k{a.k}", f"max_conf_k{a.k}", "top_partner", "top_partner_count",
                     "episode_start_sha", "provenance_ref"])
        for aid, ep, path, idst in artifacts:
            exists = path in universe
            n = n_commits.get(path, 0)
            plist = sorted(partners[path].items(), key=lambda x: (-x[1], x[0]))
            llave = [a.project, aid, ep, sha, dt_iso, path]
            for g, cnt in plist:
                wp.writerow(llave + [g, cnt, n, round(cnt / n, 4) if n else ""])
            strong = [(g, cnt) for g, cnt in plist if cnt >= a.k]
            m1 = len(strong)
            m2 = round(strong[0][1] / n, 4) if strong and n else 0.0
            top = strong[0] if strong else ("", 0)
            # evidence_status (contrato §evidencia). El contrato no fija los valores de E3;
            # ésta es la propuesta de E3, documentada en ANEXO_E3_CONTRATO.md.
            if not exists:
                ev = "no_aplicable"          # el archivo no vive en el árbol del corte
            elif idst.startswith("indeterminado"):
                ev = "no_verificable"        # la identidad no está sustentada
            elif n > 0:
                ev = "observado"
            else:
                ev = "ausente"               # existe, pero sin historia de co-change
            wf.writerow(llave + [idst, ev, int(exists), n, n_large.get(path, 0),
                                 n_skipped_prior_episode.get(path, 0), len(plist),
                                 m1, m2, top[0], top[1],
                                 episode_start.get(path, ""), manifest_name])

    with open(os.path.join(a.out, f"E3_COMMITS_USED_{tag}.csv"), "w", newline="",
              encoding="utf-8") as fu:
        w = csv.writer(fu)
        w.writerow(["sha", "committer_date", "author_date", "n_universe_files", "status"])
        for h, cd, ad, k in used:
            w.writerow([h, cd, ad, k, "used"])
        for h, cd, k in excluded_large:
            w.writerow([h, cd, "", k, f"excluded_>{a.max_files}_files"])

    manifest = {
        "script": "scripts/extract_cochange.py",
        "command": " ".join(sys.argv),
        "git_log_command": "git " + " ".join(log_cmd),
        "execution_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_version": subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip(),
        "python_version": platform.python_version(),
        "repo_remote": git_opt(a.repo, "remote", "get-url", "origin",
                               default="(sin remoto: repositorio local o de prueba)"),
        "repo_head_at_run": git(a.repo, "rev-parse", "HEAD").strip(),
        "contract_version": CONTRACT_VERSION,
        "integration_key": ["project_id", "artifact_id", "episode_id", "decision_sha"],
        "identity_source": os.path.basename(a.registry) if a.registry else
                           f"HEREDADO (no conforme al contrato): {os.path.basename(a.artifacts)}",
        "project_id": a.project,
        "decision_ref": a.decision_ref,
        "decision_sha": sha,
        "decision_time": dt_iso,
        "params": {"max_files": a.max_files, "k": a.k, "include_tests": a.include_tests,
                   "roots": list(roots), "no_merges": True, "rename_detection": "-M",
                   "episode_boundary": True},
        "universe_size": len(universe),
        "n_focal_artifacts": len(artifacts),
        "registry_rows_discarded_other_cuts": registry_rows_other_cuts,
        "range": {"first_commit_used": used[-1][0], "first_commit_date": used[-1][1],
                  "last_commit_used": used[0][0], "last_commit_date": used[0][1]},
        "n_commits_in_history": len(commits),
        "n_commits_used": len(used),
        "n_commits_excluded_large": len(excluded_large),
        "temporal_check": {
            "max_committer_date_used": max_cdate.isoformat(),
            "max_author_date_used": max_adate.isoformat(),
            "all_dates_le_decision_time": temporal_ok,
            "only_ancestors_of_decision_commit": ancestry_ok,
            "commits_after_decision_in_clone_not_used": int(newer),
        },
        "ancestry_check": {
            "method": "pertenencia de cada commit usado al conjunto `git rev-list <decision_sha>`",
            "ancestors_of_decision_sha": len(ancestors),
            "commits_verified": len(used),
            "commits_not_ancestors": len(non_ancestors),
            "examples_not_ancestors": non_ancestors[:5],
        },
        "episode_check": {
            "method": "nº de episodio declarado por E2 contra las altas (status 'A') "
                      "observadas sobre la ruta canónica en la historia de este corte",
            "focal_with_episode_id": sum(1 for _a, e, _p, _s in artifacts if episode_number(e)),
            "mismatches": len(episode_mismatches),
            "examples_mismatches": episode_mismatches[:5],
            "focal_with_prior_episode_commits_excluded":
                sorted(n_skipped_prior_episode.items(), key=lambda x: -x[1])[:5],
        },
    }
    with open(os.path.join(a.out, manifest_name), "w", encoding="utf-8") as fm:
        json.dump(manifest, fm, indent=2, ensure_ascii=False)

    print(json.dumps({k: manifest[k] for k in
                      ("decision_sha", "decision_time", "identity_source", "n_focal_artifacts",
                       "n_commits_used", "n_commits_excluded_large", "temporal_check",
                       "ancestry_check", "episode_check")}, indent=2, ensure_ascii=False))
    if not temporal_ok:
        sys.exit("FALLA TEMPORAL: se usó un commit posterior al decision_time")
    if not ancestry_ok:
        sys.exit(f"FALLA DE ANCESTRÍA: {len(non_ancestors)} commits usados no pertenecen "
                 f"a la historia de {sha[:9]}: {non_ancestors[:5]}")


if __name__ == "__main__":
    main()
