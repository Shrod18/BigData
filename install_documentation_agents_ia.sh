#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

README_SRC="README_BigData_final_agents_ia.md"
SIDEBAR_SRC="_sidebar_agents_ia.md"

for f in "$README_SRC" "$SIDEBAR_SRC"; do
    if [ ! -f "$f" ]; then
        echo "❌ $f introuvable dans ~/BigData"
        exit 1
    fi
done

STAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p docs

[ -f README.md ] && cp README.md "README.md.bak-doc-agents-${STAMP}"
[ -f docs/README.md ] && cp docs/README.md "docs/README.md.bak-doc-agents-${STAMP}"
[ -f docs/_sidebar.md ] && cp docs/_sidebar.md "docs/_sidebar.md.bak-doc-agents-${STAMP}"

cp "$README_SRC" README.md
cp "$README_SRC" docs/README.md
cp "$SIDEBAR_SRC" docs/_sidebar.md

echo "✅ Documentation mise à jour."
echo
echo "Fichiers :"
echo "  ~/BigData/README.md"
echo "  ~/BigData/docs/README.md"
echo "  ~/BigData/docs/_sidebar.md"
echo
echo "Sauvegardes horodatées créées avant remplacement."
echo
echo "Vérification rapide :"
grep -nE 'Dashboard Agents IA|Comparaison OpenCode / Pi.dev|Détection du quota OpenRouter' README.md | head -20 || true
echo
echo "Si Docsify est déjà démarré, recharge la page avec Ctrl+F5."
