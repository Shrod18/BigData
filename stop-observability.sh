#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/BigData"
docker compose -f docker-compose.observability.yml down
echo "✅ Prometheus / Grafana arrêtés."
