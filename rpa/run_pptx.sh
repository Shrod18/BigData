#!/usr/bin/env bash
# Usage : ./rpa/run_pptx.sh [options robot, ex. --variable ITERATIONS:2 --variable MODELE:anthropic/claude-sonnet-5-5]
set -euo pipefail
cd "$(dirname "$0")/.."

manque=0
for cmd in soffice pdftoppm "${OPENCODE:-opencode}"; do
    command -v "$cmd" >/dev/null || { echo "Manque : $cmd"; manque=1; }
done
if [ "$manque" = 1 ]; then
    echo "Installer LibreOffice et poppler : sudo apt install -y libreoffice-impress poppler-utils fonts-liberation fonts-crosextra-carlito"
    echo "OpenCode : voir ton installation habituelle (commande 'opencode')."
    exit 1
fi
dispo=$(free -m | awk '/^Mem:/{print $7}')
[ "$dispo" -lt 1500 ] && echo "ATTENTION : ${dispo} Mo disponibles seulement. Arrête la plateforme (./stop-all.sh) avant de lancer LibreOffice."

[ -d .venv-rpa ] || python3 -m venv .venv-rpa
.venv-rpa/bin/pip install -q -r rpa/requirements-rpa.txt -r rpa/requirements-pptx.txt
export PATH="$PWD/.venv-rpa/bin:$PATH"
exec robot --rpa --outputdir logs/rpa/robot_pptx "$@" rpa/pptx_tasks
