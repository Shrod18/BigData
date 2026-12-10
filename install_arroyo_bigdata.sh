#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

STATE="$HOME/.local/state/bigdata"
mkdir -p "$STATE/arroyo" "$STATE/arroyo-state"

echo "===== VERIFICATION DES FICHIERS ====="
for f in \
    arroyo/opencode_etl.sql.template \
    prepare-arroyo-topics.sh \
    start-arroyo.sh \
    stop-arroyo.sh \
    status-arroyo.sh \
    test-arroyo-e2e.sh \
    docker-compose.observability.yml \
    start-observability.sh \
    stop-observability.sh \
    status-observability.sh
do
    if [ ! -f "$f" ]; then
        echo "❌ $f introuvable."
        exit 1
    fi
done

echo "✅ Pack complet."

echo
echo "===== ARROYO ====="

find_arroyo() {
    command -v arroyo 2>/dev/null || true
    [ -x "$HOME/.local/bin/arroyo" ] && echo "$HOME/.local/bin/arroyo"
    [ -x "$HOME/.cargo/bin/arroyo" ] && echo "$HOME/.cargo/bin/arroyo"
}

ARROYO_BIN="$(find_arroyo | head -1)"

if [ -z "$ARROYO_BIN" ]; then
    echo "Arroyo n'est pas installé."
    echo "Installation depuis le script officiel Arroyo..."
    curl -LsSf https://arroyo.dev/install.sh | sh

    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    ARROYO_BIN="$(find_arroyo | head -1)"
fi

if [ -z "$ARROYO_BIN" ] || [ ! -x "$ARROYO_BIN" ]; then
    echo "❌ Installation d'Arroyo non détectée."
    exit 1
fi

echo "✅ Arroyo : $ARROYO_BIN"
"$ARROYO_BIN" --version || true

echo
echo "===== SYNTAXE DES SCRIPTS ====="
for f in \
    prepare-arroyo-topics.sh \
    start-arroyo.sh \
    stop-arroyo.sh \
    status-arroyo.sh \
    test-arroyo-e2e.sh \
    start-observability.sh \
    stop-observability.sh \
    status-observability.sh
do
    bash -n "$f"
done
echo "✅ Syntaxe Shell OK."

echo
echo "===== PORTS ====="
for port in 5115 9090 3001; do
    if ss -ltn | awk '{print $4}' | grep -Eq "[:.]${port}$"; then
        echo "⚠️ Port $port déjà utilisé."
    else
        echo "✅ Port $port libre."
    fi
done

echo
echo "✅ Installation préparatoire terminée."
echo
echo "Étape suivante :"
echo "  ./prepare-arroyo-topics.sh"
echo "  ./start-arroyo.sh"
echo "  ./start-observability.sh"
