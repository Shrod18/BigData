#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

if [ ! -f dashboard.py ]; then
    echo "❌ dashboard.py introuvable dans ~/BigData"
    exit 1
fi

if [ ! -f agents_dashboard.py ]; then
    echo "❌ agents_dashboard.py introuvable dans ~/BigData"
    exit 1
fi

if [ ! -f opencode_dashboard.py ]; then
    echo "❌ opencode_dashboard.py introuvable."
    exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="dashboard.py.bak-agents-${STAMP}"
cp dashboard.py "$BACKUP"

python3 - <<'PY'
from pathlib import Path
import re

path = Path("dashboard.py")
text = path.read_text(encoding="utf-8")

import_line = "from agents_dashboard import render_agents_dashboard\n"

if import_line not in text:
    lines = text.splitlines(keepends=True)
    insert_at = 0
    for i, line in enumerate(lines[:150]):
        stripped = line.strip()
        if stripped.startswith("import ") or stripped.startswith("from "):
            insert_at = i + 1
    lines.insert(insert_at, import_line)
    text = "".join(lines)

text = text.replace('"🤖 OpenCode"', '"🤖 Agents IA"')
text = text.replace("'🤖 OpenCode'", "'🤖 Agents IA'")

lines = text.splitlines(keepends=True)

pattern = re.compile(
    r'^(?P<indent>\s*)(?:if|elif)\s+.*==\s*["\']🤖 Agents IA["\']\s*:\s*$'
)

start = None
indent = ""

for i, line in enumerate(lines):
    match = pattern.match(line.rstrip("\n"))
    if match:
        start = i
        indent = match.group("indent")
        break

if start is None:
    raise SystemExit(
        "❌ Branche Agents IA introuvable. "
        "La sauvegarde a été créée et dashboard.py n'a pas été remplacé."
    )

body_indent = indent + "    "
end = len(lines)

for j in range(start + 1, len(lines)):
    raw = lines[j]
    stripped = raw.strip()

    if stripped.startswith("# --- REDPANDA DASHBOARD START ---"):
        end = j
        break

    if raw.startswith(indent) and not raw.startswith(body_indent):
        if re.match(r'^\s*(elif|else)\b', raw):
            end = j
            break

lines = (
    lines[:start]
    + [lines[start], f"{body_indent}render_agents_dashboard()\n", "\n"]
    + lines[end:]
)

path.write_text("".join(lines), encoding="utf-8")

print("✅ Catégorie OpenCode renommée en Agents IA.")
print("✅ Sélecteur OpenCode / Pi.dev / Comparaison installé.")
print("✅ Les autres catégories ne sont pas modifiées.")
PY

PYTHON_BIN=".venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
fi

"$PYTHON_BIN" -m py_compile agents_dashboard.py dashboard.py

echo ""
echo "✅ Installation terminée."
echo "Sauvegarde : $BACKUP"
echo ""
echo "Redémarre :"
echo "  ./stop-all.sh"
echo "  ./start-all.sh"
