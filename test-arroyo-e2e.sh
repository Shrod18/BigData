#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/BigData"

ID="arroyo-e2e-$(date +%Y%m%d%H%M%S)"
TS="$(date -u '+%Y-%m-%d %H:%M:%S.000')"

JSON="$(python3 - "$ID" "$TS" <<'PY'
import json, sys
test_id, ts = sys.argv[1], sys.argv[2]
print(json.dumps({
    "timestamp": ts,
    "session_id": test_id,
    "type": "opencode_log",
    "content": f"TEST ARROYO E2E {test_id}",
    "source_file": "arroyo-e2e-test.jsonl"
}, ensure_ascii=False))
PY
)"

echo "===== ENVOI ====="
echo "$JSON" | docker exec -i redpanda-0 \
    rpk topic produce opencode.logs \
    -k "arroyo-e2e-test"

echo
echo "ID : $ID"
echo "Attente du passage Redpanda → Arroyo..."
sleep 8

echo
echo "===== TOPIC TRAITÉ ====="
FOUND_TOPIC=0
TMP="$(mktemp)"
timeout 8s docker exec redpanda-0 \
    rpk topic consume opencode.processed \
    -o '@-5m' -n 100 > "$TMP" 2>/dev/null || true

if grep -q "$ID" "$TMP"; then
    echo "✅ Message trouvé dans opencode.processed"
    FOUND_TOPIC=1
else
    echo "⚠️ Message pas encore trouvé dans opencode.processed"
fi
rm -f "$TMP"

echo
echo "===== RUSTFS PARQUET ====="
echo "Le sink Parquet ferme ses fichiers selon les checkpoints / rollovers."
echo "Attente supplémentaire de 35 s..."
sleep 35

FILES="$(aws --profile rustfs \
    --endpoint-url http://127.0.0.1:9000 \
    s3 ls s3://opencode-data/arroyo/processed/ \
    --recursive 2>/dev/null | tail -20 || true)"

if [ -n "$FILES" ]; then
    echo "$FILES"
    echo "✅ Des fichiers Arroyo sont présents dans RustFS."
else
    echo "⚠️ Aucun fichier visible pour le moment."
fi

echo
echo "===== RESULTAT ====="
if [ "$FOUND_TOPIC" -eq 1 ]; then
    echo "✅ Redpanda → Arroyo → opencode.processed fonctionne."
else
    echo "⚠️ Vérifie : tail -80 ~/.local/state/bigdata/arroyo.log"
fi
