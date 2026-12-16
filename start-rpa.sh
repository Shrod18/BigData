#!/bin/bash
# Démarrage minimal pour le robot RPA (Robot Framework).
#
# Socle (toujours) : RustFS (Docker) + dashboard Streamlit + documentation Docsify
# Options (désactivées par défaut, pour économiser la RAM) :
#   WITH_REDPANDA=1   Redpanda + console (le robot y publie ses résultats)
#   WITH_ARROYO=1     Arroyo (nécessite Redpanda)
#   WITH_LANGFLOW=1   Langflow (~900 Mo de RAM)
#   WITH_OPENCODE=1   OpenCode serve (agent)
# Exemple : WITH_REDPANDA=1 ./start-rpa.sh
#
# Non démarrés ici (voir start-all.sh) : synchronisations S3/logs, producteurs,
# Spark Streaming, worker dbt, monitoring.

PROJECT="$HOME/BigData"
STATE="$HOME/.local/state/bigdata"
mkdir -p "$STATE"
cd "$PROJECT" || exit 1

attendre_port() {  # attendre_port <port> <secondes>
    for _ in $(seq 1 "$2"); do
        nc -z 127.0.0.1 "$1" 2>/dev/null && return 0
        sleep 1
    done
    return 1
}

echo "=========================================="
echo "   DEMARRAGE MINIMAL (ROBOT RPA)"
echo "=========================================="
echo "Mémoire disponible : $(free -m | awk '/^Mem:/{print $7}') Mo"

SERVICES="streamlit docsify rustfs"

# --- Python -------------------------------------------------------------
if [ ! -f "$PROJECT/.venv/bin/activate" ]; then
    echo "ERREUR : .venv introuvable."
    exit 1
fi
source "$PROJECT/.venv/bin/activate"
PYTHON="$PROJECT/.venv/bin/python"

# --- RustFS (Docker) ----------------------------------------------------
echo "[RustFS]"
if docker compose version >/dev/null 2>&1; then
    docker compose up -d
else
    docker-compose up -d
fi
for _ in $(seq 1 20); do
    curl -s -o /dev/null http://127.0.0.1:9000 && { echo "RustFS operationnel."; break; }
    sleep 1
done

# --- Streamlit ----------------------------------------------------------
echo "[Streamlit]"
if ss -ltn | grep -q ':8501'; then
    echo "Dashboard deja actif."
else
    nohup "$PYTHON" -m streamlit run "$PROJECT/dashboard.py" \
        --server.headless true --server.fileWatcherType none \
        > "$STATE/streamlit.log" 2>&1 &
    echo $! > "$STATE/streamlit.pid"
    attendre_port 8501 30 && echo "Dashboard demarre." || echo "ATTENTION : Streamlit ne répond pas encore."
fi

# --- Docsify ------------------------------------------------------------
echo "[Docsify]"
if [ ! -f "$PROJECT/docs/index.html" ]; then
    echo "ERREUR : docs/index.html introuvable."
elif ss -ltn | grep -q ':3000'; then
    echo "Docsify deja actif."
else
    nohup "$PYTHON" -m http.server 3000 --directory "$PROJECT/docs" \
        > "$STATE/docsify.log" 2>&1 &
    echo $! > "$STATE/docsify.pid"
    echo "Docsify demarre."
fi

# --- Options ------------------------------------------------------------
if [ "${WITH_REDPANDA:-0}" = "1" ]; then
    echo "[Redpanda]"
    if [ -x "$PROJECT/start-redpanda.sh" ]; then
        "$PROJECT/start-redpanda.sh" || true
        if attendre_port 19092 40; then
            echo "Redpanda operationnel."
            SERVICES="$SERVICES redpanda_console"
        else
            echo "ATTENTION : Redpanda indisponible sur :19092."
        fi
    else
        echo "ATTENTION : start-redpanda.sh introuvable."
    fi
fi

if [ "${WITH_ARROYO:-0}" = "1" ]; then
    echo "[Arroyo]"
    ARROYO_BIN="$HOME/.cargo/bin/arroyo"
    if pgrep -f "$ARROYO_BIN cluster" >/dev/null; then
        echo "Arroyo deja actif."
        SERVICES="$SERVICES arroyo"
    elif [ -x "$ARROYO_BIN" ]; then
        nohup "$ARROYO_BIN" cluster > "$STATE/arroyo-cluster.log" 2>&1 &
        echo $! > "$STATE/arroyo-cluster.pid"
        attendre_port 5115 30 && { echo "Arroyo operationnel."; SERVICES="$SERVICES arroyo"; } \
            || echo "ATTENTION : Arroyo n'écoute pas sur :5115."
    else
        echo "ATTENTION : binaire Arroyo introuvable."
    fi
fi

if [ "${WITH_LANGFLOW:-0}" = "1" ]; then
    echo "[Langflow]"
    if timeout 120s docker compose -p bigdata-langflow -f docker-compose.langflow.yml up -d; then
        LANGFLOW_IP=$(docker inspect \
            -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' bigdata-langflow)
        pkill -TERM -u "$(id -u)" -f '^socat TCP4-LISTEN:7862,' || true
        if [[ "$LANGFLOW_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
            nohup socat TCP4-LISTEN:7862,bind=127.0.0.1,reuseaddr,fork \
                TCP4:"$LANGFLOW_IP":7860 > /tmp/langflow-proxy.log 2>&1 < /dev/null &
            SERVICES="$SERVICES langflow"
            echo "Langflow : http://localhost:7862 (initialisation en cours)"
        else
            echo "ERREUR : adresse IP Langflow invalide."
        fi
    else
        echo "ERREUR : impossible de demarrer Langflow."
    fi
fi

if [ "${WITH_OPENCODE:-0}" = "1" ]; then
    echo "[OpenCode]"
    OPENCODE_BIN="$(command -v opencode 2>/dev/null || true)"
    [ -z "$OPENCODE_BIN" ] && [ -x "$HOME/.opencode/bin/opencode" ] && OPENCODE_BIN="$HOME/.opencode/bin/opencode"
    if [ -z "$OPENCODE_BIN" ]; then
        echo "OpenCode introuvable."
    elif pgrep -f "opencode serve" >/dev/null; then
        echo "OpenCode deja actif."
    else
        nohup "$OPENCODE_BIN" serve > "$STATE/opencode.log" 2>&1 &
        echo $! > "$STATE/opencode.pid"
        echo "OpenCode demarre."
    fi
fi

# --- Liste lue par le robot (rpa/config.py) -----------------------------
echo "$SERVICES" > "$STATE/rpa_services"

echo ""
echo "=========================================="
echo " PRET. Services pour le robot : $SERVICES"
echo "=========================================="
echo "Mémoire disponible : $(free -m | awk '/^Mem:/{print $7}') Mo"
echo "Lancer le robot : ./rpa/run.sh"
