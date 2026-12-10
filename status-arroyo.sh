#!/usr/bin/env bash
set -euo pipefail

STATE="$HOME/.local/state/bigdata"
PID_FILE="$STATE/arroyo.pid"
LOG_FILE="$STATE/arroyo.log"

echo "======================================"
echo "  ARROYO"
echo "======================================"

if [ -f "$PID_FILE" ]; then
    PID="$(cat "$PID_FILE" 2>/dev/null || true)"
else
    PID=""
fi

if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    echo "🟢 Processus : actif (PID $PID)"
else
    echo "🔴 Processus : inactif"
fi

if ss -ltn | awk '{print $4}' | grep -Eq '[:.]5115$'; then
    echo "🟢 Port 5115 : actif"
else
    echo "⚪ Port 5115 : non détecté"
fi

echo
echo "Topics :"
if docker ps --format '{{.Names}}' | grep -qx redpanda-0; then
    docker exec redpanda-0 rpk topic list \
        | grep -E 'NAME|opencode.logs|opencode.processed' || true
else
    echo "Redpanda non démarré."
fi

echo
echo "RustFS / arroyo/processed :"
aws --profile rustfs \
    --endpoint-url http://127.0.0.1:9000 \
    s3 ls s3://opencode-data/arroyo/processed/ \
    --recursive 2>/dev/null | tail -10 || true

echo
echo "Dernier log Arroyo :"
tail -25 "$LOG_FILE" 2>/dev/null || echo "Aucun log."
