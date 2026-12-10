#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

for f in agents_dashboard.py pi_live_dashboard.py pi_stats_reader.py; do
    if [ ! -f "$f" ]; then
        echo "❌ $f introuvable dans ~/BigData"
        exit 1
    fi
done

STAMP="$(date +%Y%m%d-%H%M%S)"
cp agents_dashboard.py "agents_dashboard.py.bak-pi-import-${STAMP}"

python3 - <<'PY'
from pathlib import Path

p = Path("agents_dashboard.py")
s = p.read_text(encoding="utf-8")

old = """try:
    from pi_live_dashboard import (
        render_pi_live_dashboard,
        _project_session_files,
        _read_session,
    )
    PI_LIVE_AVAILABLE = True
except Exception:
    PI_LIVE_AVAILABLE = False
"""

new = """try:
    from pi_live_dashboard import render_pi_live_dashboard
    PI_LIVE_AVAILABLE = True
    PI_LIVE_IMPORT_ERROR = ""
except Exception as exc:
    PI_LIVE_AVAILABLE = False
    PI_LIVE_IMPORT_ERROR = repr(exc)

try:
    from pi_stats_reader import (
        project_session_files as _project_session_files,
        read_session as _read_session,
    )
    PI_STATS_AVAILABLE = True
    PI_STATS_IMPORT_ERROR = ""
except Exception as exc:
    PI_STATS_AVAILABLE = False
    PI_STATS_IMPORT_ERROR = repr(exc)
"""

if old not in s:
    raise SystemExit(
        "❌ Bloc d'import Pi attendu introuvable dans agents_dashboard.py. "
        "Aucune modification appliquée."
    )

s = s.replace(old, new, 1)

s = s.replace(
    """    if not PI_LIVE_AVAILABLE:
        return {
""",
    """    if not PI_STATS_AVAILABLE:
        return {
""",
    1,
)

s = s.replace(
    """    if not PI_LIVE_AVAILABLE:
        st.warning(
            "`pi_live_dashboard.py` n'est pas disponible. "
            "Installe d'abord le suivi Pi temps réel."
        )
        return
""",
    """    if not PI_STATS_AVAILABLE:
        st.warning(
            "Le lecteur de statistiques Pi.dev n'est pas disponible : "
            f"{PI_STATS_IMPORT_ERROR}"
        )
        return
""",
    1,
)

s = s.replace(
    """            st.warning(
                "`pi_live_dashboard.py` est absent. "
                "Le suivi temps réel Pi.dev n'est pas disponible."
            )
""",
    """            st.warning(
                "Le suivi temps réel Pi.dev n'a pas pu être importé : "
                f"{PI_LIVE_IMPORT_ERROR}"
            )
""",
    1,
)

p.write_text(s, encoding="utf-8")
print("✅ Import Pi.dev corrigé.")
PY

PYTHON_BIN=".venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
fi

echo
echo "===== VERIFICATION ====="

"$PYTHON_BIN" -m py_compile agents_dashboard.py pi_live_dashboard.py pi_stats_reader.py

"$PYTHON_BIN" - <<'PY'
import agents_dashboard

print("PI_LIVE_AVAILABLE =", agents_dashboard.PI_LIVE_AVAILABLE)
print("PI_STATS_AVAILABLE =", agents_dashboard.PI_STATS_AVAILABLE)

if not agents_dashboard.PI_LIVE_AVAILABLE:
    print("Erreur live :", agents_dashboard.PI_LIVE_IMPORT_ERROR)

if not agents_dashboard.PI_STATS_AVAILABLE:
    print("Erreur stats :", agents_dashboard.PI_STATS_IMPORT_ERROR)
PY

echo
echo "✅ Correction terminée."
echo "Sauvegarde : agents_dashboard.py.bak-pi-import-${STAMP}"
echo
echo "Redémarre ensuite :"
echo "  ./stop-all.sh"
echo "  ./start-all.sh"
