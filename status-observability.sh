#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/BigData"

echo "===== OBSERVABILITE ====="
docker compose -f docker-compose.observability.yml ps || true

echo
if curl -fsS --max-time 3 http://127.0.0.1:9090/-/ready >/dev/null 2>&1; then
    echo "🟢 Prometheus : http://localhost:9090"
else
    echo "🔴 Prometheus : indisponible"
fi

if curl -fsS --max-time 3 http://127.0.0.1:3001/api/health >/dev/null 2>&1; then
    echo "🟢 Grafana    : http://localhost:3001"
else
    echo "🔴 Grafana    : indisponible"
fi

echo
echo "Redpanda /public_metrics :"
curl -fsS --max-time 3 http://127.0.0.1:19644/public_metrics \
    | grep '^redpanda_cluster_brokers' \
    | head -5 || true
