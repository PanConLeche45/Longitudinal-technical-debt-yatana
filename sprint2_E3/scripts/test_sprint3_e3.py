#!/usr/bin/env python3
"""
test_sprint3_e3.py — Autoprueba de la línea E3 contra el contrato de datos v1.0
Proyecto: Gestión de la Deuda Técnica (continuidad post-CIMPS)
Autora: Yatana Roa

Qué comprueba
-------------
Construye un repositorio Git CONTROLADO con historia conocida (la misma del anexo
EXPECTED_FIXTURE.md acordado con E2) y corre sobre él el extractor y el integrador.
No necesita ningún clon externo ni ninguna salida previa: sólo git y Python.

  POSITIVAS
    P1  La integración del corte T3 produce 3 filas y 0 incidencias.
    P2  Beta@T3 es una reintroducción: cuenta 1 commit y NO hereda los 3 anteriores.
    P3  prior_commits de E2 coincide con n_commits_e3 de E3 en los 3 artefactos.
    P4  E3 deriva por su cuenta el mismo nº de episodio que declara E2 (0 discrepancias).
    P5  Dos corridas seguidas producen bytes idénticos (determinismo).
    P6  M1/M2 de Gamma valen 1 y 1.0: su único socio (Beta) co-cambia en los 3 commits
        de su episodio. M1/M2 de Beta valen 0: con un solo commit no hay repetición (k=2).

  NEGATIVAS (deben abortar o quedar registradas, nunca pasar en silencio)
    N1  Llave duplicada en E3            -> aborta y no escribe ningún CSV.
    N2  Fila de OTRO corte en E3         -> se descarta y queda anotada.
    N3  Todas las filas de otro corte    -> aborta (no produce una tabla vacía).
    N4  Falta episode_id en la llave     -> aborta con LLAVE INCOMPLETA.
    N5  Registro de identidad de otro corte -> el extractor aborta.
    N6  exists_at_decision = 0           -> queda registrado en issues.
    N7  E2 marca el artefacto no elegible -> queda registrado en issues.

Uso:
    python3 sprint2_E3/scripts/test_sprint3_e3.py
    py sprint2_E3/scripts/test_sprint3_e3.py          (Windows / Git Bash)
"""
import csv, json, os, shutil, subprocess, sys, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
EXTRACTOR = os.path.join(AQUI, "extract_cochange.py")
INTEGRADOR = os.path.join(AQUI, "integrate_e1_e2_e3.py")
PY = sys.executable
CASOS = []


def chk(nombre, cond, detalle=""):
    CASOS.append((nombre, bool(cond), detalle))


def construir_fixture(dest):
    """Historia controlada (idéntica a EXPECTED_FIXTURE.md):
         c1 (T1) alta de Alpha y Beta
         c2      renombre Alpha->Gamma; modifica Beta
         c3 (T2) alta de Delta; baja de Beta
         c4 (T3) modifica Gamma; REINTRODUCE Beta  -> Beta abre el episodio #ep2
    """
    if os.path.isdir(dest):
        shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)

    def g(*args, fecha=None):
        env = dict(os.environ)
        if fecha:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{fecha}T12:00:00-06:00"
        r = subprocess.run(["git", "-C", dest, *args], capture_output=True, text=True, env=env)
        if r.returncode != 0:
            sys.exit(f"fixture: git {' '.join(args)} -> {r.stderr.strip()[:160]}")

    def w(nombre, texto):
        with open(os.path.join(dest, nombre), "w", newline="\n", encoding="utf-8") as f:
            f.write(texto)

    g("init", "-q")
    g("config", "user.name", "Fixture Bot")
    g("config", "user.email", "fixture@example.com")
    g("config", "commit.gpgsign", "false")
    w("Alpha.java", "class Alpha {}\n")
    w("Beta.java", "class Beta { int a; }\n")
    g("add", "Alpha.java", "Beta.java")
    g("commit", "-q", "-m", "c1: alta de Alpha y Beta", fecha="2020-01-01")
    g("tag", "cut-T1")
    g("mv", "Alpha.java", "Gamma.java")
    w("Beta.java", "class Beta { int a; int b; }\n")
    g("add", "-A")
    g("commit", "-q", "-m", "c2: rename Alpha->Gamma; modifica Beta", fecha="2020-02-01")
    w("Delta.java", "class Delta {}\n")
    g("rm", "-q", "Beta.java")
    g("add", "-A")
    g("commit", "-q", "-m", "c3: alta de Delta; baja de Beta", fecha="2020-03-01")
    g("tag", "cut-T2")
    w("Gamma.java", "class Gamma { void x(){} }\n")
    w("Beta.java", "class Beta { String s; }\n")
    g("add", "-A")
    g("commit", "-q", "-m", "c4: modifica Gamma; reintroduce Beta", fecha="2020-04-01")
    g("tag", "cut-T3")


def sha_de(repo, ref):
    return subprocess.run(["git", "-C", repo, "rev-list", "-n1", ref],
                          capture_output=True, text=True).stdout.strip()


def escribir_csv(ruta, filas, columnas):
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, restval="")
        w.writeheader()
        w.writerows(filas)


def leer_csv(ruta):
    with open(ruta, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def correr(args):
    return subprocess.run([PY, *args], capture_output=True, text=True)


def main():
    base = tempfile.mkdtemp(prefix="e3_test_")
    repo = os.path.join(base, "repo")
    entradas = os.path.join(base, "in")
    os.makedirs(entradas)
    construir_fixture(repo)
    t2, t3 = sha_de(repo, "cut-T2"), sha_de(repo, "cut-T3")

    # --- Entradas que publicaría E2 según el contrato, para el corte T3 -------
    # Los valores son los que fija EXPECTED_FIXTURE.md y que la autoprueba de E2
    # verifica por su lado (Beta@T3 = reintroducción, prior_commits = 1, #ep2).
    reg_cols = ["project_id", "artifact_id", "episode_id", "decision_sha",
                "path_at_decision", "identity_status"]
    registro = [
        {"project_id": "fixture", "artifact_id": "Alpha.java", "episode_id": "Alpha.java#ep1",
         "decision_sha": t3, "path_at_decision": "Gamma.java",
         "identity_status": "sustentada_renombre"},
        {"project_id": "fixture", "artifact_id": "Beta.java", "episode_id": "Beta.java#ep2",
         "decision_sha": t3, "path_at_decision": "Beta.java",
         "identity_status": "indeterminado_reintroduccion"},
        {"project_id": "fixture", "artifact_id": "Delta.java", "episode_id": "Delta.java#ep1",
         "decision_sha": t3, "path_at_decision": "Delta.java",
         "identity_status": "sustentada"},
    ]
    reg = os.path.join(entradas, "E2_REGISTRO_IDENTIDAD.csv")
    escribir_csv(reg, registro, reg_cols)

    e2_cols = reg_cols + ["decision_time", "eligibility_status", "motivo",
                          "change_type", "prior_commits", "churn", "distinct_contributors"]
    prior = {"Alpha.java": 3, "Beta.java": 1, "Delta.java": 1}
    e2_filas = []
    for r in registro:
        f = dict(r)
        f.update({"decision_time": "2020-04-01T12:00:00-06:00", "eligibility_status": "elegible",
                  "motivo": "", "change_type": "modificado",
                  "prior_commits": prior[r["artifact_id"]], "churn": 1,
                  "distinct_contributors": 1})
        e2_filas.append(f)
    e2 = os.path.join(entradas, "E2_DATASET_CONTRATO.csv")
    escribir_csv(e2, e2_filas, e2_cols)

    # --- Extracción E3 sobre T3 ----------------------------------------------
    salida = os.path.join(base, "out")
    r = correr([EXTRACTOR, "--repo", repo, "--project", "fixture", "--decision-ref", "cut-T3",
                "--registry", reg, "--roots", "", "--out", salida])
    if r.returncode != 0:
        print(r.stdout); print(r.stderr)
        sys.exit("El extractor falló sobre el fixture; no se puede seguir.")
    tag = "fixture_2020-04-01_mf50"
    feats = os.path.join(salida, f"E3_COCHANGE_FEATURES_{tag}.csv")
    man = os.path.join(salida, f"E3_RUN_MANIFEST_{tag}.json")
    F = {x["artifact_id"]: x for x in leer_csv(feats)}
    M = json.load(open(man, encoding="utf-8"))

    # P2, P4, P6
    chk("Beta@T3 cuenta 1 commit (no hereda el episodio anterior)",
        F["Beta.java"]["n_commits_e3"] == "1", f'n_commits_e3={F["Beta.java"]["n_commits_e3"]}')
    chk("Beta@T3 excluye explícitamente 3 commits del episodio previo",
        F["Beta.java"]["n_commits_episodio_previo_no_contados"] == "3",
        f'excluidos={F["Beta.java"]["n_commits_episodio_previo_no_contados"]}')
    chk("Gamma (artifact_id Alpha.java) cuenta 3 commits por renombre",
        F["Alpha.java"]["n_commits_e3"] == "3")
    chk("E3 deriva el mismo nº de episodio que declara E2 (0 discrepancias)",
        M["episode_check"]["mismatches"] == 0, str(M["episode_check"]["mismatches"]))
    chk("M1/M2 de Gamma = 1 y 1.0 (su socio co-cambia en todo su episodio)",
        F["Alpha.java"]["ccd_k2"] == "1" and F["Alpha.java"]["max_conf_k2"] == "1.0",
        f'M1={F["Alpha.java"]["ccd_k2"]} M2={F["Alpha.java"]["max_conf_k2"]}')
    chk("M1/M2 de Beta = 0 (un solo commit, sin repetición con k=2)",
        F["Beta.java"]["ccd_k2"] == "0" and float(F["Beta.java"]["max_conf_k2"]) == 0.0)
    chk("evidence_status de Beta = no_verificable (identidad indeterminada)",
        F["Beta.java"]["evidence_status"] == "no_verificable", F["Beta.java"]["evidence_status"])
    chk("decision_time en ISO con zona horaria (no una fecha suelta)",
        F["Beta.java"]["decision_time"] == "2020-04-01T12:00:00-06:00")
    chk("decision_sha completo de 40 caracteres en la llave",
        len(F["Beta.java"]["decision_sha"]) == 40)

    def integra(csv_e3, carpeta, csv_e2=e2):
        os.makedirs(carpeta, exist_ok=True)
        return correr([INTEGRADOR, "--project", "fixture", "--repo", repo,
                       "--e2", csv_e2, "--e3", csv_e3, "--e3-manifest", man,
                       "--out", carpeta])

    # --- P1, P3 ---------------------------------------------------------------
    p1 = os.path.join(base, "p1")
    r = integra(feats, p1)
    chk_json = os.path.join(p1, f"INTEGRATION_CHECKS_{tag}.json")
    ok_p1 = r.returncode == 0 and os.path.exists(chk_json)
    C = json.load(open(chk_json, encoding="utf-8")) if ok_p1 else {}
    chk("P1 integración correcta: código 0, 3 filas, 0 incidencias",
        ok_p1 and C.get("rows") == 3 and not C.get("issues"),
        f'código={r.returncode} filas={C.get("rows")} issues={C.get("issues")}')
    if ok_p1:
        filas = leer_csv(os.path.join(p1, f"INTEGRATED_E1_E2_E3_{tag}.csv"))
        acuerdo = all(f["e2_prior_commits"] == f["e3_n_commits_e3"] for f in filas)
        chk("P3 prior_commits (E2) = n_commits_e3 (E3) en los 3 artefactos", acuerdo,
            "; ".join(f'{f["artifact_id"]}: E2={f["e2_prior_commits"]} E3={f["e3_n_commits_e3"]}'
                      for f in filas))

    # --- P5 determinismo -------------------------------------------------------
    salida2 = os.path.join(base, "out2")
    correr([EXTRACTOR, "--repo", repo, "--project", "fixture", "--decision-ref", "cut-T3",
            "--registry", reg, "--roots", "", "--out", salida2])
    f2 = os.path.join(salida2, f"E3_COCHANGE_FEATURES_{tag}.csv")
    chk("P5 dos corridas del extractor producen el mismo CSV (determinismo)",
        open(feats, "rb").read() == open(f2, "rb").read())

    # --- N1 llave duplicada ----------------------------------------------------
    filas_e3 = leer_csv(feats)
    cols_e3 = list(filas_e3[0])
    n1_csv = os.path.join(entradas, "e3_duplicado.csv")
    escribir_csv(n1_csv, filas_e3 + [filas_e3[0]], cols_e3)
    n1 = os.path.join(base, "n1")
    r = integra(n1_csv, n1)
    sin_csv = not [x for x in os.listdir(n1) if x.endswith(".csv")]
    chk("N1 llave duplicada en E3: aborta y no escribe ningún CSV",
        r.returncode != 0 and sin_csv and "LLAVE DUPLICADA" in (r.stdout + r.stderr),
        f"código={r.returncode}, csv_escritos={not sin_csv}")

    # --- N2 una fila de otro corte --------------------------------------------
    ajena = dict(filas_e3[0]); ajena["decision_sha"] = t2
    n2_csv = os.path.join(entradas, "e3_corte_ajeno.csv")
    escribir_csv(n2_csv, filas_e3 + [ajena], cols_e3)
    n2 = os.path.join(base, "n2")
    r = integra(n2_csv, n2)
    C2 = json.load(open(os.path.join(n2, f"INTEGRATION_CHECKS_{tag}.json"), encoding="utf-8")) \
        if r.returncode == 0 else {}
    chk("N2 fila de otro corte en E3: se descarta y queda anotada",
        C2.get("filas_descartadas_otro_corte_E3") == 1 and C2.get("rows") == 3,
        f'descartadas={C2.get("filas_descartadas_otro_corte_E3")} filas={C2.get("rows")}')

    # --- N3 todas las filas de otro corte --------------------------------------
    n3_csv = os.path.join(entradas, "e3_todo_ajeno.csv")
    escribir_csv(n3_csv, [dict(f, decision_sha=t2) for f in filas_e3], cols_e3)
    r = integra(n3_csv, os.path.join(base, "n3"))
    chk("N3 todas las filas de otro corte: aborta en vez de integrar una tabla vacía",
        r.returncode != 0 and "no aporta ninguna fila del corte" in (r.stdout + r.stderr),
        f"código={r.returncode}")

    # --- N4 falta episode_id ---------------------------------------------------
    n4_csv = os.path.join(entradas, "e3_sin_episodio.csv")
    escribir_csv(n4_csv, [dict(f, episode_id="") for f in filas_e3], cols_e3)
    r = integra(n4_csv, os.path.join(base, "n4"))
    chk("N4 sin episode_id: aborta con LLAVE INCOMPLETA",
        r.returncode != 0 and "LLAVE INCOMPLETA" in (r.stdout + r.stderr),
        f"código={r.returncode}")

    # --- N5 registro de identidad de otro corte --------------------------------
    reg_ajeno = os.path.join(entradas, "registro_corte_ajeno.csv")
    escribir_csv(reg_ajeno, [dict(x, decision_sha=t2) for x in registro], reg_cols)
    r = correr([EXTRACTOR, "--repo", repo, "--project", "fixture", "--decision-ref", "cut-T3",
                "--registry", reg_ajeno, "--roots", "", "--out", os.path.join(base, "n5")])
    chk("N5 registro de identidad de otro corte: el extractor aborta",
        r.returncode != 0 and "no trae ninguna fila para decision_sha" in (r.stdout + r.stderr),
        f"código={r.returncode}")

    # --- N6 archivo inexistente en el corte ------------------------------------
    n6_csv = os.path.join(entradas, "e3_no_existe.csv")
    escribir_csv(n6_csv, [dict(f, exists_at_decision="0") if i == 0 else f
                          for i, f in enumerate(filas_e3)], cols_e3)
    n6 = os.path.join(base, "n6")
    r = integra(n6_csv, n6)
    C6 = json.load(open(os.path.join(n6, f"INTEGRATION_CHECKS_{tag}.json"), encoding="utf-8")) \
        if os.path.exists(os.path.join(n6, f"INTEGRATION_CHECKS_{tag}.json")) else {}
    chk("N6 exists_at_decision = 0: queda registrado en issues",
        any("no existe en el árbol" in i for i in C6.get("issues", [])),
        str(C6.get("issues", []))[:120])

    # --- N7 artefacto no elegible ----------------------------------------------
    e2_noelig = os.path.join(entradas, "E2_no_elegible.csv")
    escribir_csv(e2_noelig, [dict(f, eligibility_status="no_elegible", motivo="eliminado")
                             if i == 0 else f for i, f in enumerate(e2_filas)], e2_cols)
    n7 = os.path.join(base, "n7")
    r = integra(feats, n7, csv_e2=e2_noelig)
    C7 = json.load(open(os.path.join(n7, f"INTEGRATION_CHECKS_{tag}.json"), encoding="utf-8")) \
        if os.path.exists(os.path.join(n7, f"INTEGRATION_CHECKS_{tag}.json")) else {}
    chk("N7 artefacto no elegible en E2: queda registrado en issues",
        any("no_elegible" in i for i in C7.get("issues", [])),
        str(C7.get("issues", []))[:120])

    # --- Resultado --------------------------------------------------------------
    print("=== AUTOPRUEBA E3 — Sprint 3 (fixture controlado, contrato v1.0) ===")
    for nombre, ok, detalle in CASOS:
        linea = f"  [{'PASA ' if ok else 'FALLA'}] {nombre}"
        if detalle and not ok:
            linea += f"\n           {detalle}"
        print(linea)
    n_ok = sum(1 for _n, ok, _d in CASOS if ok)
    print(f"\nRESULTADO: {n_ok}/{len(CASOS)} pruebas pasan "
          f"({sum(1 for n, _o, _d in CASOS if n.startswith('N'))} negativas).")
    shutil.rmtree(base, ignore_errors=True)
    return 0 if n_ok == len(CASOS) else 1


if __name__ == "__main__":
    sys.exit(main())
