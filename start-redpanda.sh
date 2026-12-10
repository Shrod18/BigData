#!/usr/bin/env bash

set -u

PROJECT="$HOME/BigData"
COMPOSE="$PROJECT/docker-compose.redpanda-ha.yml"

echo
echo "======================================"
echo "  REDPANDA HA - DEMARRAGE"
echo "======================================"

if [ ! -f "$COMPOSE" ]; then
    echo "❌ docker-compose.redpanda-ha.yml introuvable."
    exit 1
fi

cd "$PROJECT" || exit 1

docker compose -f "$COMPOSE" up -d

echo
echo "Attente des 3 brokers..."

OK=1

for port in 19092 29092 39092; do

    READY=0

    for i in $(seq 1 30); do
        if nc -z 127.0.0.1 "$port" 2>/dev/null; then
            READY=1
            break
        fi
        sleep 1
    done

    if [ "$READY" -eq 1 ]; then
        echo "✅ Kafka :$port"
    else
        echo "❌ Kafka :$port"
        OK=0
    fi
done

echo
docker ps \
    --filter name=redpanda \
    --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

if [ "$OK" -eq 1 ]; then
    echo
    echo "✅ Cluster Redpanda HA opérationnel."
else
    echo
    echo "⚠️ Au moins un broker Redpanda n'est pas disponible."
    exit 1
fi
