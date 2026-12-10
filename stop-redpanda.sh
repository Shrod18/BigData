#!/usr/bin/env bash

set -u

PROJECT="$HOME/BigData"
COMPOSE="$PROJECT/docker-compose.redpanda-ha.yml"

echo
echo "======================================"
echo "  REDPANDA HA - ARRET"
echo "======================================"

if [ -f "$COMPOSE" ]; then
    cd "$PROJECT" || exit 1
    docker compose -f "$COMPOSE" down
    echo "✅ Cluster Redpanda arrêté."
    echo "✅ Les volumes de données sont conservés."
else
    echo "⚠️ docker-compose.redpanda-ha.yml introuvable."
fi
