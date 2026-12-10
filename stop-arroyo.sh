#!/usr/bin/env bash
set -euo pipefail

STATE="$HOME/.local/state/bigdata"
PID_FILE="$STATE/arroyo.pid"

if [ ! -f "$PID_FILE" ]; then
    echo "⚪ Aucun PID Arroyo enregistré."
    pkill -f 'arroyo run.*bigdata-opencode-etl' 2>/dev/null || true
    exit 0
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"

if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    echo "Arrêt d'Arroyo (PID $PID)..."
    kill "$PID" 2>/dev/null || true

    for _ in $(seq 1 15); do
        kill -0 "$PID" 2>/dev/null || break
        sleep 1
    done

    if kill -0 "$PID" 2>/dev/null; then
        echo "Arrêt forcé..."
        kill -9 "$PID" 2>/dev/null || true
    fi
fi

rm -f "$PID_FILE"
echo "✅ Arroyo arrêté."
