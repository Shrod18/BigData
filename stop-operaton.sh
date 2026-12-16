#!/bin/bash
# Arrête le worker puis Operaton. Les processus et l'historique sont conservés (volume).
pkill -f "$HOME/BigData/operaton/worker.py" 2>/dev/null || true
pkill -TERM -u "$(id -u)" -f '^socat TCP4-LISTEN:8085,' || true
if [ -f "$HOME/.config/bigdata/operaton.env" ]; then
    docker compose -p bigdata-operaton -f "$HOME/BigData/docker-compose.operaton.yml" down
fi
echo "Operaton arrêté."
