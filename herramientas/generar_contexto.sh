#!/usr/bin/env bash
# Genera la carpeta de contexto para subir al proyecto de Claude.
#   bash herramientas/generar_contexto.sh [CARPETA_SALIDA]   (por defecto ~/balgres_contexto)
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
SALIDA="${1:-$HOME/balgres_contexto}"
cd "$RAIZ"
rm -rf "$SALIDA"
mkdir -p "$SALIDA"

cp docs/INSTRUCCIONES_PROYECTO.md "$SALIDA/00_INSTRUCCIONES.md"
cp docs/CONTEXTO.md "$SALIDA/01_CONTEXTO.md"
cp docs/OPERACION.md "$SALIDA/02_OPERACION.md"
cp compartido/contrato_api.md "$SALIDA/03_contrato_api.md"
cp servidor/DESPLIEGUE.md "$SALIDA/04_DESPLIEGUE.md"

{
  echo "# Estado del repositorio"
  echo "Generado: $(date '+%Y-%m-%d %H:%M')"
  echo "Rama: $(git rev-parse --abbrev-ref HEAD) | ultimo commit: $(git log -1 --format='%h %s')"
  echo
  echo "## Cambios sin commitear"
  git status --short || true
  echo
  echo "## Ultimos 20 commits"
  git log -20 --format='%h %ad %s' --date=short
  echo
  echo "## Pruebas"
  echo "cliente:"
  (cd cliente && python3 -m unittest discover -s tests -t . 2>&1 | tail -3) || true
  echo "servidor:"
  (cd servidor && .venv/bin/python -m unittest discover -s tests -t . 2>&1 | tail -3) || true
  echo "validador:"
  (cd validador && .venv/bin/python -m unittest discover -s tests -t . 2>&1 | tail -3) || true
  echo
  echo "## Archivos (lineas)"
  git ls-files --cached --others --exclude-standard | grep -E '\.(py|ps1|md|sh)$' | xargs wc -l
} > "$SALIDA/05_ESTADO.md"

volcar() {
  while read -r f; do
    echo "=== $f ==="
    cat "$f"
    echo
  done
}
git ls-files --cached --others --exclude-standard \
  | grep -E '\.(py|ps1|sh)$|Dockerfile$|requirements\.txt$|config\.ini\.ejemplo$' \
  | grep -v '/tests/' | sort | volcar > "$SALIDA/06_codigo.txt"
git ls-files --cached --others --exclude-standard \
  | grep -E '/tests/.*\.py$' | sort | volcar > "$SALIDA/07_pruebas.txt"

if grep -rEn '[0-9a-f]{64}|BALGRES_TOKEN=[0-9a-f]|/user:[A-Za-z]' "$SALIDA" \
    | grep -vE 'user:BALGCORP.{1,2}svc_respaldo_etiq'; then
  echo "ABORTADO: parece haber un secreto en los archivos de arriba. Quitelo del repo."
  rm -rf "$SALIDA"
  exit 1
fi
echo "Listo en $SALIDA"
ls -l "$SALIDA"
