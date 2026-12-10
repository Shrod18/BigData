#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/BigData"

docker compose -f docker-compose.observability.yml up -d

echo
echo "Attente de Prometheus / Grafana..."
sleep 4

if curl -fsS --max-time 3 http://127.0.0.1:9090/-/ready >/dev/null; then
    echo "✅ Prometheus : http://localhost:9090"
else
    echo "⚠️ Prometheus pas encore prêt."
fi

if curl -fsS --max-time 3 http://127.0.0.1:3001/api/health >/dev/null; then
    echo "✅ Grafana    : http://localhost:3001"
    echo "   Login initial : admin / admin"
else
    echo "⚠️ Grafana pas encore prêt."
fi
