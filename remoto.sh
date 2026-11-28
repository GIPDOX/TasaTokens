#!/bin/sh
# Informe de tasatokens en un equipo Linux o macOS. Solo lee; no cambia nada ni usa la red.
# Uso: sh remoto.sh [carpeta del proyecto principal] [dias]
cd "$(dirname "$0")" || exit 1
PROY="${1:-$HOME}"
DIAS="${2:-60}"
{
  python3 --version
  python3 -I run.py report --days "$DIAS" --project "$PROY"
  echo; echo "== Consumo por proyecto"; python3 -I run.py usage --by project --days "$DIAS"
} > informe-remoto.txt 2>&1
echo "Listo: $(pwd)/informe-remoto.txt"
