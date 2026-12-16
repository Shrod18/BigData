#!/bin/bash
# Démarre Operaton (moteur BPMN), déploie le processus s'il est absent et lance le worker.
PROJECT="$HOME/BigData"
STATE="$HOME/.local/state/bigdata"
ENV_FILE="$HOME/.config/bigdata/operaton.env"
PYTHON="$PROJECT/.venv/bin/python"
cd "$PROJECT" || exit 1
mkdir -p "$STATE" "$(dirname "$ENV_FILE")"

if [ ! -f "$ENV_FILE" ]; then
    (umask 077; printf 'OPERATON_BPM_ADMINUSER_ID=admin\nOPERATON_BPM_ADMINUSER_PASSWORD=%s\n' \
        "$(openssl rand -hex 12)" > "$ENV_FILE")
    echo "Identifiants générés dans $ENV_FILE"
fi

echo "Mémoire disponible : $(free -m | awk '/^Mem:/{print $7}') Mo (Operaton en utilise jusqu'à 900)"
docker compose -p bigdata-operaton -f docker-compose.operaton.yml up -d || exit 1

IP=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' bigdata-operaton)
if ! [[ "$IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "ERREUR : adresse IP Operaton invalide."
    exit 1
fi
pkill -TERM -u "$(id -u)" -f '^socat TCP4-LISTEN:8085,' || true
sleep 1
nohup socat TCP4-LISTEN:8085,bind=127.0.0.1,reuseaddr,fork TCP4:"$IP":8080 \
    > "$STATE/operaton-proxy.log" 2>&1 < /dev/null &

echo "Attente d'Operaton (jusqu'à 3 min)..."
PRET=0
for _ in $(seq 1 90); do
    # 401 = l'API répond et réclame bien le mot de passe
    if [ "$(curl -s -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8085/engine-rest/process-definition/count)" = "401" ]; then
        PRET=1
        break
    fi
    sleep 2
done
if [ "$PRET" -ne 1 ]; then
    echo "ERREUR : Operaton ne répond pas. Voir : docker logs bigdata-operaton"
    exit 1
fi

"$PYTHON" operaton/deployer.py --si-absent || exit 1

if pgrep -f "$PROJECT/operaton/worker.py" >/dev/null; then
    echo "Worker Operaton déjà actif."
else
    nohup "$PYTHON" "$PROJECT/operaton/worker.py" \
        > "$STATE/operaton-worker.log" 2>&1 < /dev/null &
    echo "Worker Operaton lancé."
fi

echo "Operaton     : http://localhost:8085/operaton/app/"
echo "API (Modeler): http://localhost:8085/engine-rest"
echo "Identifiants : $ENV_FILE"
