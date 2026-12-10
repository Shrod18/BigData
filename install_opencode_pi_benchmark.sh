#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

if [ ! -f opencode_dashboard.py ]; then
    echo "❌ opencode_dashboard.py introuvable."
    echo "Installe d'abord le dashboard OpenCode."
    exit 1
fi

if [ ! -f opencode_pi_benchmark.py ]; then
    echo "❌ opencode_pi_benchmark.py introuvable dans ~/BigData"
    exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"
cp opencode_dashboard.py "opencode_dashboard.py.bak-benchmark-${STAMP}"

python3 - <<'PY'
from pathlib import Path

p = Path("opencode_dashboard.py")
s = p.read_text(encoding="utf-8")

import_line = "from opencode_pi_benchmark import render_agent_benchmark\n"
if import_line not in s:
    marker = "import streamlit as st\n"
    if marker not in s:
        raise SystemExit("❌ Import Streamlit introuvable : aucune modification.")
    s = s.replace(marker, marker + import_line, 1)

old_tabs = '''    tab1, tab2, tab3, tab4 = st.tabs(
        ["📈 Activité", "💬 Sessions", "🔎 Explorer", "🔄 Pipeline"]
    )
'''

new_tabs = '''    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "📈 Activité",
            "💬 Sessions",
            "🔎 Explorer",
            "🔄 Pipeline",
            "⚖️ OpenCode vs Pi.dev",
        ]
    )
'''

if old_tabs in s:
    s = s.replace(old_tabs, new_tabs, 1)
elif '"⚖️ OpenCode vs Pi.dev"' not in s:
    raise SystemExit(
        "❌ Structure des onglets différente de celle attendue. "
        "La sauvegarde a été créée et le fichier original n'est pas remplacé."
    )

benchmark_block = '''    with tab5:
        render_agent_benchmark()

'''

anchor = '''    st.divider()
    st.caption(
        "La page lit uniquement les logs locaux et le cache existant : "
'''

if benchmark_block not in s:
    if anchor not in s:
        raise SystemExit(
            "❌ Fin du dashboard OpenCode introuvable. "
            "La sauvegarde a été créée et le fichier original n'est pas remplacé."
        )
    s = s.replace(anchor, benchmark_block + anchor, 1)

p.write_text(s, encoding="utf-8")
print("✅ Onglet OpenCode vs Pi.dev ajouté.")
PY

if [ -x .venv/bin/python ]; then
    .venv/bin/python -m py_compile opencode_dashboard.py opencode_pi_benchmark.py
else
    python3 -m py_compile opencode_dashboard.py opencode_pi_benchmark.py
fi

echo ""
echo "✅ Benchmark installé."
echo "Sauvegarde : opencode_dashboard.py.bak-benchmark-${STAMP}"
echo ""
echo "Redémarre ensuite :"
echo "  ./stop-all.sh"
echo "  ./start-all.sh"
