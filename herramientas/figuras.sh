#!/usr/bin/env bash
# Genera figura.svg a partir de figura.pdf (para la web) en todas las carpetas figuras/.
# Requiere pdftocairo (poppler-utils). Solo regenera si el PDF es más nuevo.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -d ejercicios ]] || exit 0
find ejercicios -path '*/figuras/*.pdf' | while read -r pdf; do
  svg="${pdf%.pdf}.svg"
  if [[ ! -f "$svg" || "$pdf" -nt "$svg" ]]; then
    pdftocairo -svg "$pdf" "$svg" && echo "svg: $svg"
  fi
done
