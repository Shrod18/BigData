#!/usr/bin/env bash
# Usage : ./rpa/run.sh [options robot, ex. --variable PUBLIER:False]
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv-rpa ] || python3 -m venv .venv-rpa
.venv-rpa/bin/pip install -q -r rpa/requirements-rpa.txt
# Node 22 fourni par le venv (Browser exige Node >= 20), sans toucher au Node système
export PATH="$PWD/.venv-rpa/bin:$PATH"
# Playwright exige le vrai binaire node, pas le lanceur Python du paquet
ln -sf "$(.venv-rpa/bin/python -c 'import nodejs_wheel, os; print(os.path.dirname(nodejs_wheel.__file__))')/bin/node" .venv-rpa/bin/node
# Première exécution : télécharge le navigateur du robot
if [ ! -f .venv-rpa/.navigateur ]; then
    rfbrowser init chromium
    touch .venv-rpa/.navigateur
fi
exec robot --rpa --outputdir logs/rpa "$@" rpa/tasks
