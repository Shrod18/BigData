#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

STATE="$HOME/.local/state/bigdata"
ARROYO_DIR="$STATE/arroyo"
PIPELINE_STATE="$STATE/arroyo-state"
PID_FILE="$STATE/arroyo.pid"
LOG_FILE="$STATE/arroyo.log"
TEMPLATE="$HOME/BigData/arroyo/opencode_etl.sql.template"
RUNTIME_SQL="$ARROYO_DIR/opencode_etl.runtime.sql"

mkdir -p "$ARROYO_DIR" "$PIPELINE_STATE"

find_arroyo() {
    command -v arroyo 2>/dev/null || true
    [ -x "$HOME/.local/bin/arroyo" ] && echo "$HOME/.local/bin/arroyo"
    [ -x "$HOME/.cargo/bin/arroyo" ] && echo "$HOME/.cargo/bin/arroyo"
}

ARROYO_BIN="$(find_arroyo | head -1)"

if [ -z "$ARROYO_BIN" ]; then
    echo "❌ Arroyo introuvable. Lance : ./install_arroyo_bigdata.sh"
    exit 1
fi

if [ -f "$PID_FILE" ]; then
    OLD_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        echo "✅ Arroyo est déjà actif (PID $OLD_PID)."
        exit 0
    fi
    rm -f "$PID_FILE"
fi

if ! nc -z 127.0.0.1 19092 2>/dev/null; then
    echo "❌ Redpanda n'écoute pas sur localhost:19092."
    echo "Lance d'abord : ./start-all.sh"
    exit 1
fi

if ! nc -z 127.0.0.1 9000 2>/dev/null; then
    echo "❌ RustFS n'écoute pas sur localhost:9000."
    exit 1
fi

if [ ! -f "$TEMPLATE" ]; then
    echo "❌ Template SQL introuvable : $TEMPLATE"
    exit 1
fi

export RUSTFS_ACCESS_KEY="${RUSTFS_ACCESS_KEY:-rustfsadmin}"
export RUSTFS_SECRET_KEY="${RUSTFS_SECRET_KEY:-rustfsadmin}"

python3 - "$TEMPLATE" "$RUNTIME_SQL" <<'PY'
import os
import sys
from pathlib import Path

src = Path(sys.argv[1]).read_text(encoding="utf-8")
src = src.replace("__RUSTFS_ACCESS_KEY__", os.environ["RUSTFS_ACCESS_KEY"])
src = src.replace("__RUSTFS_SECRET_KEY__", os.environ["RUSTFS_SECRET_KEY"])
Path(sys.argv[2]).write_text(src, encoding="utf-8")
PY

chmod 600 "$RUNTIME_SQL"

echo "[ARROYO] Démarrage..."
echo "[ARROYO] SQL        : $RUNTIME_SQL"
echo "[ARROYO] État       : $PIPELINE_STATE"
echo "[ARROYO] Log        : $LOG_FILE"
echo "[ARROYO] Parallélisme : 3"

nohup env \
    ARROYO__API__RUN_HTTP_PORT=5115 \
    ARROYO__DISABLE_TELEMETRY=true \
    "$ARROYO_BIN" run \
        --name bigdata-opencode-etl \
        --state-dir "$PIPELINE_STATE" \
        --parallelism 3 \
        < "$RUNTIME_SQL" \
        > "$LOG_FILE" 2>&1 &

PID=$!
echo "$PID" > "$PID_FILE"

for _ in $(seq 1 20); do
    if ! kill -0 "$PID" 2>/dev/null; then
        echo "❌ Arroyo s'est arrêté pendant le démarrage."
        tail -80 "$LOG_FILE" || true
        rm -f "$PID_FILE"
        exit 1
    fi

    if ss -ltn | awk '{print $4}' | grep -Eq '[:.]5115$'; then
        echo "✅ Arroyo actif (PID $PID)."
        echo "Interface / API run : http://localhost:5115"
        exit 0
    fi
    sleep 1
done

echo "⚠️ Arroyo tourne (PID $PID), mais le port 5115 n'est pas encore visible."
echo "Consulte : tail -f $LOG_FILE"
