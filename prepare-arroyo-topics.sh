#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

if ! docker ps --format '{{.Names}}' | grep -qx 'redpanda-0'; then
    echo "❌ redpanda-0 n'est pas démarré."
    echo "Lance d'abord : ./start-all.sh"
    exit 1
fi

echo "===== TOPIC SOURCE ====="
DESC="$(docker exec redpanda-0 rpk topic describe opencode.logs)"
echo "$DESC"

CURRENT="$(printf '%s\n' "$DESC" | awk '$1=="PARTITIONS"{print $2; exit}')"

if ! [[ "${CURRENT:-}" =~ ^[0-9]+$ ]]; then
    echo "❌ Impossible de lire le nombre de partitions de opencode.logs."
    exit 1
fi

if [ "$CURRENT" -lt 3 ]; then
    ADD=$((3 - CURRENT))
    echo
    echo "⚠️ opencode.logs possède $CURRENT partition(s)."
    echo "Ajout de $ADD partition(s) pour atteindre 3."
    echo "Les anciens messages restent dans leurs partitions existantes."
    docker exec redpanda-0 \
        rpk topic add-partitions opencode.logs --num "$ADD"
elif [ "$CURRENT" -eq 3 ]; then
    echo "✅ opencode.logs possède déjà 3 partitions."
else
    echo "ℹ️ opencode.logs possède déjà $CURRENT partitions (> 3). Aucune réduction."
fi

echo
echo "===== TOPIC TRAITÉ ====="
docker exec redpanda-0 \
    rpk topic create opencode.processed \
    -p 3 -r 1 --if-not-exists

echo
echo "===== VERIFICATION ====="
docker exec redpanda-0 rpk topic describe opencode.logs | sed -n '1,8p'
echo
docker exec redpanda-0 rpk topic describe opencode.processed | sed -n '1,8p'

echo
echo "✅ Topics prêts pour Arroyo."
