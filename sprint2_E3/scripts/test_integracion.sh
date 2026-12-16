#!/usr/bin/env bash
# test_integracion.sh — SUPERSEDIDO por scripts/test_sprint3_e3.py
#
# La suite del Sprint 2 dependía de rutas concretas de commons-collections, de salidas
# generadas de antemano y de la opción --artifact-map, que desapareció al adoptar la clave
# del contrato de datos v1.0 (project_id + artifact_id + episode_id + decision_sha).
#
# La suite nueva no depende de nada de eso: construye su propio repositorio controlado y
# corre 19 casos (12 positivos, 7 negativos). Este archivo se conserva sólo para que el
# comando antiguo siga funcionando.
set -u
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "test_integracion.sh está supersedido; ejecutando scripts/test_sprint3_e3.py"
echo
exec python3 "$AQUI/test_sprint3_e3.py"
