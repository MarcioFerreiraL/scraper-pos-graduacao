#!/bin/sh
# Relança o detalhar se ele travar ou sair (timeout de 50 min por execução).
# Uso: DADOS_POS=/caminho/do/dataset PYTHON=/caminho/do/venv/bin/python sh scripts/worker.sh <worker 1..3>
# Para parar: criar o arquivo 06-perfis-upe/parar
SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
cd "${DADOS_POS:?defina DADOS_POS}/06-perfis-upe" || exit 1
while [ ! -f parar ]; do
  timeout 3000 "${PYTHON:-python3}" "$SCRIPTS/perfis_upe.py" detalhar 0 "$1/3" >> "detalhar_$1.log" 2>&1
  [ -f parar ] && break
  sleep 5
done
