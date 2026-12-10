#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

for f in agents_dashboard.py opencode_pi_benchmark.py agent_comparison_stats.py; do
    if [ ! -f "$f" ]; then
        echo "❌ $f introuvable dans ~/BigData"
        exit 1
    fi
done

STAMP="$(date +%Y%m%d-%H%M%S)"
cp agents_dashboard.py "agents_dashboard.py.bak-stats-${STAMP}"
cp opencode_pi_benchmark.py "opencode_pi_benchmark.py.bak-stats-${STAMP}"

python3 - <<'PY'
from pathlib import Path

p = Path("agents_dashboard.py")
s = p.read_text(encoding="utf-8")

import_line = "from agent_comparison_stats import render_agent_comparison_stats\n"

if import_line not in s:
    marker = "import streamlit as st\n"
    if marker in s:
        s = s.replace(marker, marker + import_line, 1)
    else:
        s = import_line + s

old = '''    else:
        _render_comparison_summary()
        st.divider()

        if BENCHMARK_AVAILABLE:
            render_agent_benchmark()
        else:
            st.info(
                "Le module `opencode_pi_benchmark.py` n'est pas installé. "
                "La comparaison statistique fonctionne, mais pas le benchmark "
                "automatique même prompt / même modèle."
            )
'''

new = '''    else:
        _render_comparison_summary()
        st.divider()

        quota_blocked = render_agent_comparison_stats(_opencode_snapshot())
        st.divider()

        if quota_blocked:
            st.info(
                "Le benchmark automatique est temporairement désactivé pour éviter "
                "d'attendre inutilement un timeout alors que le quota gratuit "
                "OpenRouter est épuisé."
            )
        elif BENCHMARK_AVAILABLE:
            render_agent_benchmark()
        else:
            st.info(
                "Le module `opencode_pi_benchmark.py` n'est pas installé. "
                "La comparaison statistique fonctionne, mais pas le benchmark "
                "automatique même prompt / même modèle."
            )
'''

if old not in s:
    raise SystemExit(
        "❌ Bloc Comparaison attendu introuvable dans agents_dashboard.py. "
        "Aucune modification appliquée."
    )

s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print("✅ agents_dashboard.py modifié.")
PY

PYTHON_BIN=".venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
fi

echo
echo "===== VERIFICATION ====="

"$PYTHON_BIN" -m py_compile \
    agent_comparison_stats.py \
    agents_dashboard.py \
    opencode_pi_benchmark.py

"$PYTHON_BIN" - <<'PY'
from agent_comparison_stats import get_openrouter_quota_status
import agents_dashboard

print("✅ Imports OK")
print("Quota détecté :", get_openrouter_quota_status())
print("PI_LIVE_AVAILABLE :", agents_dashboard.PI_LIVE_AVAILABLE)
print("PI_STATS_AVAILABLE :", agents_dashboard.PI_STATS_AVAILABLE)
PY

echo
echo "✅ Installation terminée."
echo "Sauvegardes :"
echo "  agents_dashboard.py.bak-stats-${STAMP}"
echo "  opencode_pi_benchmark.py.bak-stats-${STAMP}"
echo
echo "Redémarre ensuite :"
echo "  ./stop-all.sh"
echo "  ./start-all.sh"
